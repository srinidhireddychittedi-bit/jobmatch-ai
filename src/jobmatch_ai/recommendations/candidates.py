"""Stage 1: cheaply collect a few hundred plausible jobs.

Scoring every job on every request works for 1,000 jobs but not for a million, so
recommenders first collect candidates (fast, broad) and then rank only those (slower, precise).

  profile  nearest jobs to the profile's vector       similar work, by meaning
  skills   most skills in common                      jobs the user can do, whatever the title
  saved    nearest jobs to the average of saved jobs  learned from behaviour

Their union is ranked. Each job remembers which of them found it.
"""

from collections.abc import Sequence

from pgvector.sqlalchemy import VECTOR
from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session

from jobmatch_ai.db.models import EMBEDDING_DIM, Job, JobEmbedding, JobSkill
from jobmatch_ai.search.retrieval import vector_ids

PROFILE_CANDIDATES = 200
SKILL_CANDIDATES = 100
SAVED_CANDIDATES = 100


def skill_overlap_ids(
    session: Session, skill_ids: set[int], conditions: Sequence[ColumnElement[bool]], limit: int
) -> list[int]:
    """Jobs with the most required skills in common, then the most skills in common."""
    if not skill_ids:
        return []
    required = func.count().filter(JobSkill.required)
    return list(
        session.scalars(
            select(Job.id)
            .join(JobSkill, JobSkill.job_id == Job.id)
            .where(JobSkill.skill_id.in_(skill_ids), *conditions)
            .group_by(Job.id)
            .order_by(required.desc(), func.count().desc(), Job.id)
            .limit(limit)
        )
    )


def mean_embedding(session: Session, job_ids: Sequence[int], model_name: str) -> list[float] | None:
    """The average ("centroid") of some jobs' vectors. Cosine ignores length, so the average
    needs no normalising."""
    if not job_ids:
        return None
    value = session.scalar(
        select(func.avg(JobEmbedding.embedding, type_=VECTOR(EMBEDDING_DIM))).where(
            JobEmbedding.job_id.in_(job_ids), JobEmbedding.model_name == model_name
        )
    )
    return None if value is None else [float(x) for x in value]


def generate(
    session: Session,
    *,
    profile_vector: list[float] | None,
    skill_ids: set[int],
    saved_vector: list[float] | None,
    model_name: str,
    conditions: Sequence[ColumnElement[bool]],
    scale: int = 1,
) -> dict[int, list[str]]:
    """job id -> the generators that found it. `scale` widens the pool, for when many of
    the jobs found will be filtered out afterwards."""
    found: dict[int, list[str]] = {}

    def add(job_ids: list[int], source: str) -> None:
        for job_id in job_ids:
            found.setdefault(job_id, []).append(source)

    for vector, limit, source in (
        (profile_vector, PROFILE_CANDIDATES, "profile"),
        (saved_vector, SAVED_CANDIDATES, "saved"),
    ):
        if vector is not None:
            add(vector_ids(session, vector, model_name, conditions, limit * scale), source)
    add(skill_overlap_ids(session, skill_ids, conditions, SKILL_CANDIDATES * scale), "skills")
    return found
