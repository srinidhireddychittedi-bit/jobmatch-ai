"""How well one job fits one candidate, as a few numbers between 0 and 1.

1 is a good fit, 0 a clear mismatch, and None means "we don't know": the posting doesn't say,
it hasn't been extracted yet, or the candidate gave no preference. None is kept apart from a
real 0.5 until the score is calculated, so a gap in our data is never shown as a fact.

Only what a job is about goes in: titles, skills, level, place, pay. Name, age, nationality,
schools, employers and gaps in a career are never used.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, defer

from jobmatch_ai.db.models import SENIORITIES, Job, JobEmbedding, JobSkill, Skill
from jobmatch_ai.profile.models import CandidateProfile
from jobmatch_ai.search.locations import names_a_place, place_matches

Values = dict[str, float | None]

# Cosine similarities of BGE vectors use only a narrow band. Stretching that band over 0..1
# makes them comparable with the other features. Measured on 2026-12-20 for 8 test profiles
# against 1,212 jobs: median 0.53 to 0.59, best match 0.74 to 0.79. The top of the band is
# above the best match, so the best jobs don't all get 1.0 and tie.
PROFILE_BAND = (0.55, 0.80)
# Jobs resemble other jobs more than a short profile does: against the average of 3 jobs, the
# median is 0.62 to 0.69 and the tenth nearest 0.77 to 0.87.
SAVED_BAND = (0.65, 0.90)
FRESHNESS_HALF_LIFE_DAYS = 14.0


@dataclass
class Candidate:
    profile: CandidateProfile
    skill_ids: set[int]
    vector: list[float] | None

    @property
    def seniority(self) -> str | None:
        """The stated level, or else an estimate from years of experience. The estimate stops
        at "senior": leading people doesn't follow from years."""
        if self.profile.seniority:
            return self.profile.seniority
        years = self.profile.years_experience
        if years is None:
            return None
        return "junior" if years < 2 else "mid" if years < 5 else "senior"


@dataclass
class JobFeatures:
    job: Job
    values: Values
    similarity: float | None = None
    matched_required: list[str] = field(default_factory=list)
    missing_required: list[str] = field(default_factory=list)
    matched_preferred: list[str] = field(default_factory=list)
    missing_preferred: list[str] = field(default_factory=list)


# --- The features ---------------------------------------------------------------------------


def rescale(similarity: float | None, band: tuple[float, float]) -> float | None:
    if similarity is None:
        return None
    low, high = band
    return min(1.0, max(0.0, (similarity - low) / (high - low)))


def skill_share(wanted: set[int], have: set[int]) -> float | None:
    """The share of the job's skills that the candidate has. No known skills: no answer."""
    return len(wanted & have) / len(wanted) if wanted else None


def seniority_fit(job_level: str | None, level: str | None) -> float | None:
    """1 for the same level, 0.5 one step apart, 0 further apart."""
    if job_level is None or level is None:
        return None
    steps = abs(SENIORITIES.index(job_level) - SENIORITIES.index(level))
    return {0: 1.0, 1: 0.5}.get(steps, 0.0)


def location_fit(job: Job, profile: CandidateProfile) -> float | None:
    wants = profile.remote_preference
    if wants is None and not profile.locations:
        return None  # no preference stated: no job gets a bonus for its place
    is_remote = job.remote_type == "remote"
    in_place = place_matches(job.location, profile.locations, remote=is_remote)
    if in_place is False:
        return 0.0
    if is_remote:
        if in_place is None and profile.locations and names_a_place(job.location):
            return None  # "Argentina": a place we don't know, so it may well exclude them
        # "Remote" with no place, or a candidate who named none: assume it is open to them.
        return 1.0 if wants in (None, "remote") else 0.7
    if wants == "remote":
        if in_place:
            return 0.6
        return 0.0 if job.remote_type else None  # known to need an office, or not stated
    return 1.0 if in_place else None


def salary_fit(job: Job, profile: CandidateProfile) -> float | None:
    """1 if the top of the range reaches the wish, falling to 0 at half of it. Amounts in
    different or unstated currencies aren't compared."""
    floor, top = profile.salary_floor, job.salary_max or job.salary_min
    if not floor or not top or job.currency != profile.salary_currency:
        return None
    return 1.0 if top >= floor else max(0.0, 1.0 - 2.0 * (floor - top) / floor)


def freshness(posted_at: datetime | None, now: datetime) -> float | None:
    """1 today, 0.5 after two weeks, 0.25 after four."""
    if posted_at is None:
        return None
    age_days = max(0.0, (now - posted_at).total_seconds() / 86400)
    return float(0.5 ** (age_days / FRESHNESS_HALF_LIFE_DAYS))


# --- For many jobs at once -------------------------------------------------------------------


def compute_features(
    session: Session,
    candidate: Candidate,
    job_ids: Sequence[int],
    model_name: str,
    now: datetime,
    saved_vector: list[float] | None = None,
) -> dict[int, JobFeatures]:
    """A fixed number of queries, however many jobs there are."""
    jobs = session.scalars(
        select(Job)
        .where(Job.id.in_(job_ids))
        .options(defer(Job.description), defer(Job.source_payload), defer(Job.search_vector))
    ).all()
    similarity = _similarities(session, candidate.vector, job_ids, model_name)
    saved_similarity = _similarities(session, saved_vector, job_ids, model_name)

    skills: dict[int, list[tuple[int, str, bool]]] = {}
    for job_id, skill_id, name, required in session.execute(
        select(JobSkill.job_id, Skill.id, Skill.name, JobSkill.required)
        .join(Skill)
        .where(JobSkill.job_id.in_(job_ids))
        .order_by(Skill.name)
    ):
        skills.setdefault(job_id, []).append((skill_id, name, required))

    have, profile = candidate.skill_ids, candidate.profile
    result = {}
    for job in jobs:
        listed = skills.get(job.id, [])
        values: Values = {
            "semantic": rescale(similarity.get(job.id), PROFILE_BAND),
            "required_skills": skill_share({s for s, _, required in listed if required}, have),
            "preferred_skills": skill_share({s for s, _, req in listed if not req}, have),
            "seniority": seniority_fit(job.seniority, candidate.seniority),
            "location": location_fit(job, profile),
            "salary": salary_fit(job, profile),
            "freshness": freshness(job.posted_at, now),
        }
        if saved_vector is not None:
            values["affinity"] = rescale(saved_similarity.get(job.id), SAVED_BAND)
        result[job.id] = JobFeatures(
            job=job,
            values=values,
            similarity=similarity.get(job.id),
            matched_required=[name for s, name, required in listed if required and s in have],
            missing_required=[name for s, name, required in listed if required and s not in have],
            matched_preferred=[name for s, name, req in listed if not req and s in have],
            missing_preferred=[name for s, name, req in listed if not req and s not in have],
        )
    return result


def _similarities(
    session: Session, vector: list[float] | None, job_ids: Sequence[int], model_name: str
) -> dict[int, float]:
    if vector is None:
        return {}
    similarity = 1 - JobEmbedding.embedding.cosine_distance(vector)
    rows = session.execute(
        select(JobEmbedding.job_id, similarity).where(
            JobEmbedding.job_id.in_(job_ids), JobEmbedding.model_name == model_name
        )
    )
    return {job_id: float(value) for job_id, value in rows}
