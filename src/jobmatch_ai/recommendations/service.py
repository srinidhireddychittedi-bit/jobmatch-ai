"""Recommendations for one user, from start to finish.

  1. Load the profile, its vector, and the user's decisions.
  2. Collect candidates. Jobs the user already decided on don't come back.
  3. Calculate the features of the candidates and of the decided jobs.
  4. Weights: the configured ones, or adjusted to the user's decisions.
  5. Score, sort, limit jobs per company, explain.

Without any decision (a "cold start") the profile alone does the ranking.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import ColumnElement, select
from sqlalchemy.orm import Session

from jobmatch_ai.db.models import (
    Company,
    Job,
    JobSkill,
    ProfileEmbedding,
    RecommendationImpression,
    Source,
    UserSkill,
)
from jobmatch_ai.db.queries import run_query
from jobmatch_ai.llm.embeddings import Embedder
from jobmatch_ai.profile.store import embed_profile, load_profile
from jobmatch_ai.recommendations.candidates import generate, mean_embedding
from jobmatch_ai.recommendations.explain import Explanation, explain
from jobmatch_ai.recommendations.features import Candidate, JobFeatures, compute_features
from jobmatch_ai.recommendations.interactions import latest_decisions
from jobmatch_ai.recommendations.scoring import (
    Weights,
    cap_per_company,
    contributions,
    personalise,
)
from jobmatch_ai.recommendations.weights import DEFAULT_WEIGHTS
from jobmatch_ai.search.filters import base_conditions, exclude_conditions

Ranking = Literal["vector", "weighted"]
DEFAULT_COMPANY_CAP = 2


class NoProfileError(Exception):
    """The user has no saved profile, so there is nothing to compare jobs with."""


class JobCard(BaseModel):
    id: int
    title: str
    company: str | None
    location: str | None
    remote_type: str | None
    seniority: str | None
    employment_type: str | None
    salary_min: int | None
    salary_max: int | None
    currency: str | None
    posted_at: datetime | None
    url: str
    source: str
    attribution: str | None  # shown next to the job, as each source's terms ask
    status: str  # a saved job may have expired


class RecommendedJob(JobCard):
    score: float
    contributions: dict[str, float]  # weight × value; they add up to `score`
    features: dict[str, float | None]  # 0..1, null = unknown
    explanation: Explanation


class Recommendations(BaseModel):
    ranking: Ranking
    personalised: bool
    weights: dict[str, float]
    weight_factors: dict[str, float]  # what the user's decisions changed
    liked: int
    dismissed: int
    candidates: int
    notes: list[str]
    results: list[RecommendedJob]


@dataclass
class Scored:
    """A ranked list before it is turned into an answer. The evaluation uses it directly."""

    job_ids: list[int]
    features: dict[int, JobFeatures]
    parts: dict[int, dict[str, float]]
    found_by: dict[int, list[str]]
    weights: Weights
    candidate: Candidate
    liked: int
    dismissed: int


def load_candidate(session: Session, user_id: int, embedder: Embedder) -> Candidate:
    stored = load_profile(session, user_id, embedder.model_name)
    if stored is None:
        raise NoProfileError
    embed_profile(session, user_id, stored.profile, embedder)  # does nothing if it is up to date
    row = session.get(ProfileEmbedding, (user_id, embedder.model_name), populate_existing=True)
    skill_ids = session.scalars(select(UserSkill.skill_id).where(UserSkill.user_id == user_id))
    vector = None if row is None else [float(x) for x in row.embedding]
    return Candidate(stored.profile, set(skill_ids), vector)


def rank_jobs(
    session: Session,
    user_id: int,
    embedder: Embedder,
    *,
    limit: int = 10,
    company_cap: int | None = DEFAULT_COMPANY_CAP,
    ranking: Ranking = "weighted",
    personalised: bool = True,
    hide_mismatches: bool = False,
    base_weights: dict[str, float] = DEFAULT_WEIGHTS,
    conditions: Sequence[ColumnElement[bool]] = (),
    now: datetime | None = None,
) -> Scored:
    now = now or datetime.now(UTC)
    candidate = load_candidate(session, user_id, embedder)
    decisions = latest_decisions(session, user_id)
    use_decisions = personalised and ranking == "weighted"
    saved_vector = (
        mean_embedding(session, decisions.liked, embedder.model_name) if use_decisions else None
    )
    if ranking == "vector" and candidate.vector is not None:
        base_weights = {"semantic": 1.0}

    found_by = generate(
        session,
        profile_vector=candidate.vector,
        skill_ids=candidate.skill_ids if ranking == "weighted" or not candidate.vector else set(),
        saved_vector=saved_vector,
        model_name=embedder.model_name,
        conditions=[
            *base_conditions(),
            *exclude_conditions(candidate.profile.excluded_keywords),
            Job.id.not_in(decisions.all),
            *conditions,
        ],
        scale=5 if hide_mismatches else 1,
    )
    features = compute_features(
        session, candidate, [*found_by, *decisions.all], embedder.model_name, now, saved_vector
    )
    pool = [job_id for job_id in found_by if job_id in features]
    if hide_mismatches:
        pool = [j for j in pool if not _is_mismatch(features[j])]

    weights = Weights(dict(base_weights))
    if use_decisions:
        weights = personalise(
            base_weights,
            liked=[features[j].values for j in decisions.liked if j in features],
            dismissed=[features[j].values for j in decisions.dismissed if j in features],
            pool=[features[j].values for j in pool],
            has_affinity=saved_vector is not None,
        )
    parts = {j: contributions(features[j].values, weights.values) for j in pool}
    # Equal scores: the more similar job first, then the id, so that the order is repeatable.
    ranked = sorted(
        pool, key=lambda j: (-sum(parts[j].values()), -(features[j].similarity or 0.0), j)
    )
    if company_cap is not None:
        companies = {j: features[j].job.company_id for j in pool}
        ranked = cap_per_company(ranked, companies, company_cap, limit)
    return Scored(
        ranked[:limit],
        features,
        parts,
        found_by,
        weights,
        candidate,
        len(decisions.liked),
        len(decisions.dismissed),
    )


def _is_mismatch(item: JobFeatures) -> bool:
    """Known to be in the wrong place, or to pay less than the wish. Unknown isn't a mismatch."""
    place, pay = item.values["location"], item.values["salary"]
    return place == 0.0 or (pay is not None and pay < 1.0)


def recommend(
    session: Session,
    user_id: int,
    embedder: Embedder,
    *,
    limit: int = 10,
    company_cap: int = DEFAULT_COMPANY_CAP,
    ranking: Ranking = "weighted",
    personalised: bool = True,
    hide_mismatches: bool = False,
    base_weights: dict[str, float] = DEFAULT_WEIGHTS,
    now: datetime | None = None,
) -> Recommendations:
    """The answer for the API. Also records what was shown; the caller commits."""
    scored = rank_jobs(
        session,
        user_id,
        embedder,
        limit=limit,
        company_cap=company_cap,
        ranking=ranking,
        personalised=personalised,
        hide_mismatches=hide_mismatches,
        base_weights=base_weights,
        now=now,
    )
    cards = {card.id: card for card in load_cards(session, scored.job_ids)}
    results = []
    for job_id in scored.job_ids:
        item, parts = scored.features[job_id], scored.parts[job_id]
        results.append(
            RecommendedJob(
                **cards[job_id].model_dump(),
                score=round(sum(parts.values()), 4),
                contributions={name: round(value, 4) for name, value in parts.items()},
                features={
                    name: None if value is None else round(value, 3)
                    for name, value in item.values.items()
                },
                explanation=explain(item, parts, scored.candidate, scored.found_by[job_id]),
            )
        )
    session.add_all(
        RecommendationImpression(
            user_id=user_id,
            job_id=job_id,
            position=position,
            ranking=ranking,
            personalised=scored.weights.personalised,
        )
        for position, job_id in enumerate(scored.job_ids, start=1)
    )
    session.flush()
    return Recommendations(
        ranking=ranking,
        personalised=scored.weights.personalised,
        weights={name: round(value, 4) for name, value in scored.weights.values.items()},
        weight_factors={name: round(value, 3) for name, value in scored.weights.factors.items()},
        liked=scored.liked,
        dismissed=scored.dismissed,
        candidates=len(scored.found_by),
        notes=_notes(scored),
        results=results,
    )


def _notes(scored: Scored) -> list[str]:
    notes = []
    if scored.candidate.vector is None:
        notes.append(
            "Your profile has no embedding, so only jobs that share skills with it were found. "
            "Add a target title, or try again later."
        )
    if not scored.job_ids:
        notes.append("No job was found. A target title and skills in your profile help most.")
    shown = [scored.features[job_id].values for job_id in scored.job_ids]
    without = sum(values["required_skills"] is None for values in shown)
    if without:
        notes.append(f"The required skills are unknown for {without} of these {len(shown)} jobs.")
    return notes


def explain_job(
    session: Session, user_id: int, job_id: int, embedder: Embedder, now: datetime | None = None
) -> tuple[str, Explanation]:
    """Title and explanation of one job. Raises LookupError if the job doesn't exist."""
    candidate = load_candidate(session, user_id, embedder)
    item = compute_features(
        session, candidate, [job_id], embedder.model_name, now or datetime.now(UTC)
    ).get(job_id)
    if item is None:
        raise LookupError(job_id)
    parts = contributions(item.values, DEFAULT_WEIGHTS)
    return item.job.title, explain(item, parts, candidate, [])


def load_cards(session: Session, job_ids: Sequence[int]) -> list[JobCard]:
    """In the given order. Unknown ids are skipped."""
    rows = session.execute(
        select(Job, Company.name, Source.name, Source.attribution)
        .join(Source, Source.id == Job.source_id)
        .outerjoin(Company, Company.id == Job.company_id)
        .where(Job.id.in_(job_ids))
    )
    fields = JobCard.model_fields.keys() - {"company", "source", "attribution"}
    cards = {
        job.id: JobCard(
            company=company,
            source=source,
            attribution=attribution,
            **{name: getattr(job, name) for name in fields},
        )
        for job, company, source, attribution in rows
    }
    return [cards[job_id] for job_id in job_ids if job_id in cards]


# --- Skill gaps -----------------------------------------------------------------------------


class SkillGap(BaseModel):
    skill: str
    jobs_requiring: int
    jobs_preferring: int


class SkillGaps(BaseModel):
    liked_jobs: int
    jobs_with_known_skills: int  # only these can show a gap
    gaps: list[SkillGap]  # in those jobs, but not in the profile


def skill_gaps(session: Session, user_id: int, limit: int = 20) -> SkillGaps:
    liked = latest_decisions(session, user_id).liked
    known = session.scalars(
        select(JobSkill.job_id).where(JobSkill.job_id.in_(liked)).distinct()
    ).all()
    rows = run_query(session, "user_skill_gap", user_id=user_id, limit=limit)
    return SkillGaps(
        liked_jobs=len(liked),
        jobs_with_known_skills=len(known),
        gaps=[SkillGap(**row._mapping) for row in rows],
    )
