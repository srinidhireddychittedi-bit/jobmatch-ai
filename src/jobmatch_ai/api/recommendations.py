"""Recommendations, decisions about jobs, and skill gaps. Logic: jobmatch_ai/recommendations/."""

from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Path, Query
from pydantic import BaseModel, ConfigDict, Field

from jobmatch_ai.api.deps import CurrentUserId, DbSession, EmbedderDep, ResumeLLM
from jobmatch_ai.config import get_settings
from jobmatch_ai.db.models import Job
from jobmatch_ai.ingest.skills import SkillMatcher
from jobmatch_ai.recommendations import interactions
from jobmatch_ai.recommendations.explain import Explanation, summarise
from jobmatch_ai.recommendations.service import (
    DEFAULT_COMPANY_CAP,
    JobCard,
    NoProfileError,
    Ranking,
    Recommendations,
    SkillGaps,
    explain_job,
    load_cards,
    recommend,
    skill_gaps,
)

router = APIRouter(prefix="/me", tags=["recommendations"])

JobId = Annotated[int, Path(ge=1, le=2**63 - 1)]
NO_PROFILE = HTTPException(409, "Save a profile first, so that jobs can be compared with it.")
NO_JOB = HTTPException(404, "This job doesn't exist.")


@router.get("/recommendations")
def get_recommendations(
    db: DbSession,
    user_id: CurrentUserId,
    embedder: EmbedderDep,
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
    company_cap: Annotated[int, Query(ge=1, le=50)] = DEFAULT_COMPANY_CAP,
    ranking: Ranking | None = None,
    personalised: bool = True,
    hide_mismatches: bool = False,
) -> Recommendations:
    """Jobs that fit the saved profile, best first, each with its reasons.

    - `ranking`: `weighted` (several features) or `vector` (only similarity to the profile).
    - `personalised`: adjust the weights to your saved and dismissed jobs. Needs three.
    - `hide_mismatches`: leave out jobs known to be in the wrong place or to pay too little.
      Jobs that don't say stay in.
    - `company_cap`: at most this many jobs per company.
    """
    settings = get_settings()
    try:
        response = recommend(
            db,
            user_id,
            embedder,
            limit=limit,
            company_cap=company_cap,
            ranking=ranking or settings.recommendation_ranking,
            personalised=personalised,
            hide_mismatches=hide_mismatches,
            base_weights=settings.recommendation_weights,
        )
    except NoProfileError:
        raise NO_PROFILE from None
    db.commit()  # keeps the impressions, and the profile's vector if it was missing
    return response


class SummaryResponse(BaseModel):
    job_id: int
    summary: str
    method: Literal["llm", "template"]
    explanation: Explanation


@router.get("/recommendations/{job_id}/summary")
def get_summary(
    job_id: JobId,
    db: DbSession,
    user_id: CurrentUserId,
    embedder: EmbedderDep,
    llm: ResumeLLM,
    use_ai: bool = False,
) -> SummaryResponse:
    """Why this job fits or doesn't, with the missing skills.

    With `use_ai`, the job title, the reasons and the matching skills go to the LLM provider,
    which rewords the reasons. The answer is checked, and the plain text is used if it fails.
    """
    try:
        title, explanation = explain_job(db, user_id, job_id, embedder)
    except NoProfileError:
        raise NO_PROFILE from None
    except LookupError:
        raise NO_JOB from None
    text, method = summarise(llm if use_ai else None, title, explanation, SkillMatcher(db))
    db.commit()
    return SummaryResponse(job_id=job_id, summary=text, method=method, explanation=explanation)


class InteractionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_id: int = Field(ge=1, le=2**63 - 1)
    type: Literal["view", "save", "apply", "dismiss"]


class InteractionResponse(BaseModel):
    id: int


@router.post("/interactions", status_code=201)
def add_interaction(
    body: InteractionRequest, db: DbSession, user_id: CurrentUserId
) -> InteractionResponse:
    """Record a view or a decision. The latest decision on a job counts."""
    if db.get(Job, body.job_id) is None:
        raise NO_JOB
    interaction = interactions.record(db, user_id, body.job_id, body.type)
    db.commit()
    return InteractionResponse(id=interaction.id)


@router.delete("/interactions/{job_id}", status_code=204)
def remove_interactions(job_id: JobId, db: DbSession, user_id: CurrentUserId) -> None:
    """Forget what you did with this job, so that it can be recommended again."""
    if db.get(Job, job_id) is None:
        raise NO_JOB
    interactions.forget(db, user_id, job_id)
    db.commit()


@router.get("/saved")
def get_saved(db: DbSession, user_id: CurrentUserId) -> list[JobCard]:
    """Saved and applied jobs, newest first. Dismissing a job removes it."""
    return load_cards(db, interactions.latest_decisions(db, user_id).liked[::-1])


@router.get("/skill-gaps")
def get_skill_gaps(db: DbSession, user_id: CurrentUserId) -> SkillGaps:
    """Skills that your saved jobs ask for and your profile doesn't have.

    Most postings' skills haven't been read yet: compare `jobs_with_known_skills` with
    `liked_jobs`. No gap listed doesn't mean that there is none.
    """
    return skill_gaps(db, user_id)
