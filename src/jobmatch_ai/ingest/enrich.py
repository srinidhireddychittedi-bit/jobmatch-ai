"""Turn a source record (+ optional LLM extraction) into final job column values.

Precedence for each field, highest first:
  1. What the source states explicitly (structured API fields).
  2. For seniority: a level named in the title ("Senior", "Staff").
  3. What the LLM extracted, after checking it against the text (grounding).
If none of them states a value, it stays unknown. A title that names several levels
("(Senior) Consultant", "Staff/Senior Engineer") also means unknown.

`build_job_values` is a pure function of (RawJob, extraction, source): the same
inputs always give the same row. Re-running it is always safe.
"""

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any

from jobmatch_ai.ingest.connectors.base import RawJob, annualize
from jobmatch_ai.ingest.extraction import JobExtraction, stated_skills
from jobmatch_ai.ingest.text import content_hash, html_to_text, title_levels

# Text used for embeddings. bge-small reads at most 512 tokens (~2,000 chars),
# so the start of the posting (title, company, location, intro) is what counts.
EMBEDDING_TEXT_CHARS = 2000

# An amount without a stated period is read as yearly only from here up.
MIN_YEARLY_SALARY = 10_000

# These sources' tags name a department or job category ("Sales", "Cybersecurity"), not a
# skill the candidate needs.
CATEGORY_TAG_SOURCES = {"arbeitnow", "jobicy"}
# Finding one of these in the text proves nothing: "the rest of the team", "ready to go".
ORDINARY_WORDS = {"excel", "go", "r", "rest"}


@dataclass
class JobValues:
    columns: dict[str, Any]
    required_skills: list[str] = field(default_factory=list)
    optional_skills: list[str] = field(default_factory=list)


# --- RawJob <-> JSON (stored in jobs.source_payload) ------------------------------


def raw_to_payload(raw: RawJob) -> dict[str, Any]:
    payload = asdict(raw)
    for key in ("posted_at", "expires_at"):
        if payload[key] is not None:
            payload[key] = payload[key].isoformat()
    return payload


def payload_to_raw(payload: dict[str, Any]) -> RawJob:
    data = dict(payload)
    for key in ("posted_at", "expires_at"):
        if data.get(key):
            data[key] = datetime.fromisoformat(data[key])
    return RawJob(**data)


def raw_content_hash(raw: RawJob) -> str:
    """Hash of everything the source told us. Any change -> row update,
    re-embedding and re-extraction (extraction is cached by this hash too)."""
    return content_hash(raw_to_payload(raw))


# --- Building the final values ------------------------------------------------------


def build_job_values(raw: RawJob, extraction: JobExtraction | None, source: str) -> JobValues:
    ex = extraction
    salary_min, salary_max, currency = raw.salary_min, raw.salary_max, raw.currency
    if salary_min is None and salary_max is None and ex is not None:
        salary_min, salary_max = _yearly(ex)
        currency = ex.salary_currency if (salary_min or salary_max) else None
    if salary_min is not None and salary_max is not None and salary_min > salary_max:
        # A swapped range in the posting shouldn't break the CHECK constraint.
        salary_min, salary_max = salary_max, salary_min

    columns = {
        "title": raw.title,
        "description": html_to_text(raw.description_html),
        "location": raw.location,
        "url": raw.url,
        "posted_at": raw.posted_at,
        "expires_at": raw.expires_at,
        "remote_type": raw.remote_type or (ex.remote_type if ex else None),
        "employment_type": raw.employment_type or (ex.employment_type if ex else None),
        "seniority": raw.seniority or _seniority(raw.title, ex),
        "salary_min": salary_min,
        "salary_max": salary_max,
        "currency": currency,
        "salary_text": raw.salary_text,
        "source_payload": raw_to_payload(raw),
        "content_hash": raw_content_hash(raw),
    }
    required = list(ex.required_skills) if ex else []
    optional = (list(ex.nice_to_have_skills) if ex else []) + tag_skills(raw, source)
    return JobValues(columns, required, optional)


def tag_skills(raw: RawJob, source: str) -> list[str]:
    """Tags that may count as skills: nice-to-have, never required, because tags don't say
    which. Like an extracted skill, a tag must also be in the posting's text."""
    if source in CATEGORY_TAG_SOURCES:
        return []
    return stated_skills(raw, [tag for tag in raw.tags if tag.lower() not in ORDINARY_WORDS])


def _seniority(title: str, extraction: JobExtraction | None) -> str | None:
    levels = title_levels(title)
    if levels:
        return next(iter(levels)) if len(levels) == 1 else None
    return extraction.seniority if extraction else None


def _yearly(extraction: JobExtraction) -> tuple[int | None, int | None]:
    low, high = extraction.salary_min, extraction.salary_max
    if extraction.salary_period is None and max(low or 0, high or 0) < MIN_YEARLY_SALARY:
        return None, None  # "25 EUR" with no period: not a yearly salary
    return (
        annualize(low, extraction.salary_period),
        annualize(high, extraction.salary_period),
    )


def embedding_text(title: str, company: str, location: str | None, description: str) -> str:
    header = " | ".join(part for part in (title, company, location) if part)
    return f"{header}\n\n{description}"[:EMBEDDING_TEXT_CHARS]
