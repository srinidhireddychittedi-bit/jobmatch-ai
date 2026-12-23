"""Loads the synthetic demonstration jobs (dataset.json) as the source "demo".

The postings go through the same embedding text and skill vocabulary as ingested ones, so
search and recommendations treat them like real jobs. Their skill lists were written with each
made-up posting (see the dataset's note), so the job pages show skills without an LLM.
"""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from jobmatch_ai.db.models import Company, Job, JobEmbedding, JobSkill, Source, User
from jobmatch_ai.demo import DATASET, SOURCE
from jobmatch_ai.ingest.enrich import embedding_text
from jobmatch_ai.ingest.skills import SkillMatcher, sync_vocabulary
from jobmatch_ai.llm.embeddings import Embedder


class SeedRefused(Exception):
    """The database isn't one the demonstration data may go into."""


def load_dataset() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(DATASET.read_text())
    return data


def dataset_version() -> str:
    """The dataset's name and the first 12 hex digits of its SHA-256, e.g. demo-v1:3f2a..."""
    return f"{load_dataset()['version']}:{hashlib.sha256(DATASET.read_bytes()).hexdigest()[:12]}"


def seed_jobs(
    session: Session, embedder: Embedder, now: datetime | None = None, *, allow_users: bool = False
) -> dict[str, int]:
    """Add the demonstration jobs; the caller commits. Refuses a database that has accounts
    (the public demonstration must never share a database with people's data) or that already
    has the demonstration jobs."""
    now = now or datetime.now(UTC)
    if not allow_users and session.scalar(select(func.count()).select_from(User)):
        raise SeedRefused("this database has user accounts; the demonstration needs its own")
    data = load_dataset()
    if session.scalar(select(Source.id).where(Source.name == SOURCE)) is not None:
        raise SeedRefused("the demonstration jobs are already loaded")

    sync_vocabulary(session)
    matcher = SkillMatcher(session)
    meta = data["source"]
    source = Source(name=SOURCE, base_url=meta["base_url"], attribution=meta["attribution"],
                    terms_url=None, last_synced_at=now)  # fmt: skip
    session.add(source)
    session.flush()
    version = dataset_version()
    rows: list[tuple[Job, str]] = []
    for key, spec in data["jobs"].items():
        company = Company(name=spec["company"], normalized_name=f"{SOURCE}-{key}")
        session.add(company)
        session.flush()
        content_hash = hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()
        job = Job(
            source_id=source.id, external_id=key, company_id=company.id, title=spec["title"],
            description=spec["description"], location=spec["location"],
            remote_type=spec["remote_type"], employment_type=spec["employment_type"],
            seniority=spec["seniority"], salary_min=spec["salary_min"],
            salary_max=spec["salary_max"], currency=spec["currency"],
            url=f"https://example.com/demo-jobs/{key}",
            posted_at=now - timedelta(days=spec["days_ago"]),
            content_hash=content_hash,
            source_payload={"synthetic": True, "dataset": version},
            # The skills below are the posting's own; marks them as known (api/jobs.py).
            extraction_hash=content_hash,
        )  # fmt: skip
        session.add(job)
        session.flush()
        rows.append((job, spec["company"]))
        for required, names in ((True, spec["required"]), (False, spec["preferred"])):
            for skill_id in {s for name in names for s in matcher.match(name)}:
                session.merge(JobSkill(job_id=job.id, skill_id=skill_id, required=required))

    texts = [embedding_text(job.title, company, job.location, job.description)
             for job, company in rows]  # fmt: skip
    for (job, _), vector in zip(rows, embedder.embed_documents(texts), strict=True):
        session.add(JobEmbedding(job_id=job.id, model_name=embedder.model_name, embedding=vector,
                                 content_hash=job.content_hash, embedded_at=now))  # fmt: skip
    session.flush()
    return {"jobs": len(rows)}
