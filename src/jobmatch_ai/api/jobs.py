"""GET /jobs/{id}: one job's page. Public, like search: the sources publish their listings
openly, and some of them (Remotive) ask that the listings aren't put behind a sign-up."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path
from sqlalchemy import select

from jobmatch_ai.api.deps import DbSession, limit_ip
from jobmatch_ai.api.errors import ApiError
from jobmatch_ai.config import get_settings
from jobmatch_ai.db.models import Job, JobSkill, Skill
from jobmatch_ai.recommendations.service import JobCard, load_cards

router = APIRouter(tags=["search"])

MAX_DESCRIPTION_CHARS = 20_000


class JobDetails(JobCard):
    salary_text: str | None
    description: str  # plain text, as the source published it (shortened if very long)
    # None: the posting hasn't been read for skills yet, so "no skills listed" would be wrong.
    required_skills: list[str] | None
    preferred_skills: list[str] | None


@router.get("/jobs/{job_id}", dependencies=[Depends(limit_ip("job_ip"))])
def get_job(job_id: Annotated[int, Path(ge=1, le=2**63 - 1)], db: DbSession) -> JobDetails:
    """A job with its posting text and the skills read from it. Expired jobs are still shown,
    marked by `status`, because a saved job can expire."""
    job = db.get(Job, job_id)
    cards = load_cards(db, [job_id])
    shown = get_settings().job_sources
    if job is None or not cards or (shown is not None and cards[0].source not in shown):
        raise ApiError(404, "This job doesn't exist.", "job_not_found")
    required: list[str] | None = None
    preferred: list[str] | None = None
    if job.extraction_hash is not None:
        skills = db.execute(
            select(Skill.name, JobSkill.required).join(JobSkill).where(JobSkill.job_id == job_id)
        ).all()
        required = sorted(name for name, is_required in skills if is_required)
        preferred = sorted(name for name, is_required in skills if not is_required)
    return JobDetails(
        **cards[0].model_dump(),
        salary_text=job.salary_text,
        description=job.description[:MAX_DESCRIPTION_CHARS],
        required_skills=required,
        preferred_skills=preferred,
    )
