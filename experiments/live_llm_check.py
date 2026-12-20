"""Check the real LLM provider on a few inputs: extraction and query understanding.

    uv run python experiments/live_llm_check.py extract
    uv run python experiments/live_llm_check.py queries

This spends API quota (about 5 and 8 requests). `extract` uses the same code path as
the backfill and saves its results to the database. Reports go to evals/results/.
"""

import argparse
import json
import re
import time
from pathlib import Path
from typing import Any

import groq
import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from jobmatch_ai.config import get_settings
from jobmatch_ai.db.models import ExtractionCache, Job, JobSkill, Skill, Source
from jobmatch_ai.db.session import get_engine
from jobmatch_ai.evals import results
from jobmatch_ai.ingest.enrich import payload_to_raw
from jobmatch_ai.ingest.extraction import (
    PROMPT_VERSION,
    build_messages,
    extract,
    input_hash,
)
from jobmatch_ai.ingest.sync import backfill_extractions
from jobmatch_ai.llm.base import LLMResponse, Message
from jobmatch_ai.llm.groq_client import GroqClient
from jobmatch_ai.search.query_understanding import parse_with_rules, understand_query

LABELS_PATH = Path("evals/data/extraction_labels.json")
QUERIES_PATH = Path("evals/data/query_understanding_cases.json")
LIMIT_HEADERS = "x-ratelimit-"
SECONDS_BETWEEN_QUERIES = 7  # stay under the per-minute limits


def redact(message: str) -> str:
    """Provider errors can name the account; keep that out of saved files."""
    return re.sub(r"(org|gsk)_\w+", r"\1_[hidden]", message)


class RecordingLLM:
    """A GroqClient that also records every HTTP attempt, its time and the limit headers."""

    def __init__(self, timeout: float, max_retries: int) -> None:
        settings = get_settings()
        if settings.groq_api_key is None:
            raise SystemExit("JOBMATCH_GROQ_API_KEY is not set")
        key = settings.groq_api_key.get_secret_value().strip()
        self.http: list[dict[str, Any]] = []
        self.calls: list[dict[str, Any]] = []
        self._inner = GroqClient(
            key, settings.extraction_model, timeout, max_retries, settings.llm_reasoning_effort
        )
        self.model = self._inner.model
        self._inner._client = groq.Groq(
            api_key=key,
            timeout=timeout,
            max_retries=max_retries,
            http_client=httpx.Client(event_hooks={"response": [self._record]}),
        )

    def _record(self, response: httpx.Response) -> None:
        headers = {
            name: value
            for name, value in response.headers.items()
            if name.startswith(LIMIT_HEADERS) or name == "retry-after"
        }
        self.http.append({"status": response.status_code, **headers})

    def complete(
        self,
        messages: list[Message],
        *,
        json_schema: dict[str, Any] | None = None,
        schema_name: str = "response",
    ) -> LLMResponse:
        started = time.perf_counter()
        call: dict[str, Any] = {"error": None}
        self.calls.append(call)
        try:
            response = self._inner.complete(
                messages, json_schema=json_schema, schema_name=schema_name
            )
        except Exception as exc:
            call["error"] = redact(f"{type(exc).__name__}: {exc}")
            raise
        finally:
            call["seconds"] = round(time.perf_counter() - started, 3)
        call["input_tokens"] = response.usage.input_tokens
        call["output_tokens"] = response.usage.output_tokens
        call["messages_hash"] = input_hash(messages)
        return response


class NoLLM:
    """Fails if called: proves that a second extraction is served from the cache."""

    model = "none"

    def complete(self, messages: list[Message], **_: Any) -> LLMResponse:
        raise AssertionError("the cache should have answered")


# --- Extraction ------------------------------------------------------------------


def words(text: str) -> str:
    return " ".join(re.findall(r"[\w+#.]+", text.lower()))


def score_job(
    session: Session, job: Job, expected: dict[str, Any], extracted: dict[str, Any], text: str
) -> dict[str, Any]:
    skills = extracted["required_skills"] + extracted["nice_to_have_skills"]
    linked = session.execute(
        select(Skill.name, JobSkill.required)
        .join(JobSkill, JobSkill.skill_id == Skill.id)
        .where(JobSkill.job_id == job.id)
    ).all()
    required = {name for name, is_required in linked if is_required}
    everything = {name for name, _ in linked}
    core_found = [
        any(spelling in skill.lower() for spelling in spellings for skill in skills)
        for spellings in expected["core_skills"]
    ]
    return {
        "title": job.title,
        "extracted": extracted,
        "fields": {
            name: {"got": extracted[name], "accepted": accepted, "ok": extracted[name] in accepted}
            for name, accepted in expected["fields"].items()
        },
        "core_skills_found": sum(core_found),
        "core_skills_expected": len(core_found),
        "core_skills_missed": [
            spellings[0]
            for spellings, found in zip(expected["core_skills"], core_found, strict=True)
            if not found
        ],
        # A cheap check for invented skills: the words never occur in the posting.
        "skills_not_in_text": [s for s in skills if words(s) not in words(text)],
        "linked_required": sorted(required),
        "linked_optional": sorted(everything - required),
        "canonical_missed": sorted(
            (set(expected["canonical_required"]) - required)
            | (set(expected["canonical_any"]) - everything)
        ),
        "stored": {
            name: getattr(job, name)
            for name in (
                "seniority",
                "remote_type",
                "employment_type",
                "salary_min",
                "salary_max",
                "currency",
            )
        },  # fmt: skip
        "cut_off": expected["cut_off"],
    }


def check_extraction() -> None:
    labels = json.loads(LABELS_PATH.read_text())
    llm = RecordingLLM(timeout=60.0, max_retries=5)
    with Session(get_engine()) as session:
        source = session.scalars(select(Source).where(Source.name == "arbeitnow")).one()
        jobs = {
            f"arbeitnow:{job.external_id}": job
            for job in session.scalars(select(Job).where(Job.source_id == source.id))
        }
        started = time.perf_counter()
        totals = backfill_extractions(
            session, llm, len(labels["jobs"]), sources=["arbeitnow"], token_budget=20_000
        )
        seconds = time.perf_counter() - started

        rows: dict[str, dict[str, Any]] = {}
        for key, expected in labels["jobs"].items():
            job = jobs[key]
            session.refresh(job)
            messages = build_messages(payload_to_raw(job.source_payload))
            cached = session.get(ExtractionCache, (input_hash(messages), PROMPT_VERSION))
            if cached is None:
                rows[key] = {"title": job.title, "failed": True}
                continue
            row = score_job(session, job, expected, cached.result, messages[1]["content"])
            row["saved"] = job.extraction_hash == job.content_hash
            again = extract(session, NoLLM(), payload_to_raw(job.source_payload))
            row["second_run_from_cache"] = again.cache_hit
            row["input_tokens"], row["output_tokens"] = cached.input_tokens, cached.output_tokens
            row["attempts"] = [c for c in llm.calls if c.get("messages_hash") == cached.input_hash]
            rows[key] = row
        session.rollback()

    report = results.stamp(
        "llm_extraction",
        model=llm.model,
        prompt_version=PROMPT_VERSION,
        labels_by=labels["labels_by"],
        human_reviewed=labels["human_reviewed"],
        wall_seconds=round(seconds, 2),
        totals={
            "extracted": totals.extracted,
            "failed": totals.failed,
            "cache_hits": totals.extraction_cache_hits,
            "input_tokens": totals.input_tokens,
            "output_tokens": totals.output_tokens,
            "cost_usd": float(totals.cost_usd),
        },
        calls=llm.calls,
        http=llm.http,
        jobs=rows,
    )
    scored = [row for row in rows.values() if "fields" in row]
    checks = [field for row in scored for field in row["fields"].values()]
    lines = [
        f"# Live extraction check: {report['generated_at']}",
        "",
        f"Model `{llm.model}`, prompt `{PROMPT_VERSION}`, commit `{report['commit']}`. "
        "Five postings is a smoke test, not an accuracy estimate. The expected answers were "
        "written by an AI assistant before the run and **not reviewed by a human**.",
        "",
        f"Extracted {totals.extracted}, failed {totals.failed}. "
        f"Fields correct: {sum(c['ok'] for c in checks)}/{len(checks)}. "
        f"Core skills found: {sum(r['core_skills_found'] for r in scored)}"
        f"/{sum(r['core_skills_expected'] for r in scored)}. "
        f"Tokens: {totals.input_tokens} in, {totals.output_tokens} out. "
        f"Wall time: {seconds:.1f} s.",
        "",
    ]
    lines += results.table(
        ["Posting", "Wrong fields", "Core skills", "Skills not in the text", "Canonical missed"],
        [
            [
                row["title"].replace("|", "/"),
                ", ".join(
                    f"{name}={field['got']}"
                    for name, field in row["fields"].items()
                    if not field["ok"]
                )
                or "none",
                f"{row['core_skills_found']}/{row['core_skills_expected']}",
                ", ".join(row["skills_not_in_text"]) or "none",
                ", ".join(row["canonical_missed"]) or "none",
            ]
            for row in scored
        ],
    )
    print(json.dumps(report, indent=1, default=str))
    print("saved", results.save(report, "\n".join(lines) + "\n"))


# --- Query understanding -----------------------------------------------------------


def compare(parsed: dict[str, Any], expected: dict[str, Any]) -> list[str]:
    """Names of the fields that differ from the expected filters."""

    def same(got: Any, want: Any) -> bool:
        if isinstance(want, list):
            return sorted(map(str.lower, got)) == sorted(map(str.lower, want))
        return bool(got == want)

    return [name for name, want in expected.items() if not same(parsed[name], want)]


def check_queries() -> None:
    cases = json.loads(QUERIES_PATH.read_text())
    settings = get_settings()
    # The same limits as production search: a short timeout and no retries.
    llm = RecordingLLM(timeout=settings.query_timeout_seconds, max_retries=0)
    rows: list[dict[str, Any]] = []
    for number, case in enumerate(cases["cases"]):
        if number:
            time.sleep(SECONDS_BETWEEN_QUERIES)
        understood = understand_query(case["query"], llm)
        rules = parse_with_rules(case["query"]).model_dump()
        parsed = understood.parsed.model_dump()
        rows.append(
            {
                "query": case["query"],
                "method": understood.method,
                "seconds": llm.calls[-1]["seconds"],
                "input_tokens": understood.usage.input_tokens,
                "output_tokens": understood.usage.output_tokens,
                "llm": parsed if understood.method == "llm" else None,
                "llm_wrong": compare(parsed, case["expected"]),
                "rules": rules,
                "rules_wrong": compare(rules, case["expected"]),
            }
        )
    report = results.stamp(
        "llm_queries",
        model=llm.model,
        timeout_seconds=settings.query_timeout_seconds,
        labels_by=cases["labels_by"],
        human_reviewed=cases["human_reviewed"],
        calls=llm.calls,
        http=llm.http,
        queries=rows,
    )
    lines = [
        f"# Live query understanding check: {report['generated_at']}",
        "",
        f"Model `{llm.model}`, {settings.query_timeout_seconds:g} s timeout, no retries. "
        f"{len(rows)} hand-picked queries: a smoke test, not an accuracy estimate. The expected "
        "filters were written by an AI assistant before the run and **not reviewed by a human**.",
        "",
    ]
    lines += results.table(
        ["Query", "Parsed by", "Seconds", "Tokens", "LLM: wrong fields", "Rules: wrong fields"],
        [
            [
                row["query"],
                row["method"],
                row["seconds"],
                row["input_tokens"] + row["output_tokens"],
                ", ".join(row["llm_wrong"]) or "none",
                ", ".join(row["rules_wrong"]) or "none",
            ]
            for row in rows
        ],
    )
    print(json.dumps(report, indent=1, default=str))
    print("saved", results.save(report, "\n".join(lines) + "\n"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("what", choices=["extract", "queries"])
    {"extract": check_extraction, "queries": check_queries}[parser.parse_args().what]()
