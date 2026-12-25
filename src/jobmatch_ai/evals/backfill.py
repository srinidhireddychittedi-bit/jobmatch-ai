"""Extract a fixed plan of 200 more postings, a few each day, within the free API quota.

  uv run python -m jobmatch_ai.evals.backfill reserve      # once: set the final test set aside
  uv run python -m jobmatch_ai.evals.backfill plan         # once: choose the 200 postings
  uv run python -m jobmatch_ai.evals.backfill status       # progress and today's allowance
  uv run python -m jobmatch_ai.evals.backfill run          # LIVE: the next batch, then it ends

`run` can be stopped and repeated at any time. Each posting is saved as soon as it is done, finished
ones are skipped, and repeated text comes from the cache. It never goes beyond the allowance.

The reserved postings (extraction_holdout.json) are for the final extraction test in phase 7.
Nothing here prints them, and `ingest sync` and `ingest extract` leave them out too.
"""

import argparse
import json
import math
import random
import re
import time
from collections import Counter
from collections.abc import Iterable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Protocol

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from jobmatch_ai.db.models import AgentMessage, ExtractionCache, Job, QueryLog, Source
from jobmatch_ai.db.session import get_engine
from jobmatch_ai.evals import results
from jobmatch_ai.evals.extraction_eval import SAMPLE_PATH, TOKENS_PER_MINUTE, language
from jobmatch_ai.evals.live import RecordingLLM, redact
from jobmatch_ai.ingest.reserved import reserved_keys
from jobmatch_ai.ingest.skills import SkillMatcher
from jobmatch_ai.ingest.sync import EXTRACTION_LOCK, extract_job
from jobmatch_ai.ingest.text import title_levels
from jobmatch_ai.llm.base import LLMClient, LLMError, LLMUnavailableError
from jobmatch_ai.llm.structured import StructuredOutputError

HOLDOUT_PATH = Path("evals/data/extraction_holdout.json")
PLAN_PATH = Path("evals/data/extraction_backfill_plan.json")

HOLDOUT_SIZE = 60
PLAN_SIZE = 200
MAX_PER_COMPANY = 2
SEED = 20261220

# Groq's free plan: the requests come from its response headers, the tokens from its docs.
REQUESTS_PER_DAY = 100
TOKENS_PER_DAY = 200_000
# Kept for search and development: about 70 parsed queries.
RESERVED_REQUESTS = 30
RESERVED_TOKENS = 60_000
TOKENS_PER_POSTING = 2630  # measured in the pilot
TOKENS_PER_QUERY = 820  # measured in the query check
MAX_PER_DAY = 45  # below what the average allows (53): long postings need up to 3,700 tokens
MAX_FAILURES_IN_A_ROW = 3


def allowance(requests: int, tokens: int) -> int:
    """How many postings may still be extracted, given the use of the last 24 hours."""
    by_requests = REQUESTS_PER_DAY - RESERVED_REQUESTS - requests
    by_tokens = (TOKENS_PER_DAY - RESERVED_TOKENS - tokens) // TOKENS_PER_POSTING
    return max(0, min(by_requests, by_tokens, MAX_PER_DAY))


def recent_use(session: Session) -> tuple[int, int]:
    """Requests and tokens of the last 24 hours, as far as the database knows them."""
    since = datetime.now(UTC) - timedelta(hours=24)
    postings, tokens = session.execute(
        select(
            func.count(),
            func.coalesce(
                func.sum(ExtractionCache.input_tokens + ExtractionCache.output_tokens), 0
            ),
        ).where(ExtractionCache.created_at > since)
    ).one()
    # Not every search uses the LLM, so this counts too much rather than too little.
    queries = session.scalars(select(func.count(QueryLog.id)).where(QueryLog.created_at > since))
    searches = queries.one()
    # The career assistant stores the tokens of every model call it makes.
    calls, chat_tokens = session.execute(
        select(
            func.count(),
            func.coalesce(func.sum(AgentMessage.input_tokens + AgentMessage.output_tokens), 0),
        ).where(AgentMessage.created_at > since, AgentMessage.input_tokens.is_not(None))
    ).one()
    return (
        postings + searches + calls,
        int(tokens) + searches * TOKENS_PER_QUERY + int(chat_tokens),
    )


# --- Choosing postings ----------------------------------------------------------------

CATEGORIES = [
    ("data and AI", r"\bdata\b|\bdaten|machine learning|\bml\b|\bai\b|\bki\b|analytics|scientist"),
    ("security and infrastructure", r"secur|devops|infrastru|\bsre\b|reliability|network|system"),
    ("software", r"software|developer|entwickler|développeur|front.?end|back.?end|full.?stack"),
    ("sales", r"\bsales|vertrieb|vente|account (?:exec|manager)|business development|commercial"),
    ("marketing and design", r"marketing|content|\bseo\b|social media|design|brand|creative"),
    ("product and project", r"product|produkt|project|projekt|program"),
    ("customer service", r"customer|support|kunden|client"),
    ("finance, legal and HR", r"financ|account|tax|legal|buchhalt|recruit|\bhr\b|people|controll"),
    ("other engineering", r"engineer|ingenieur|ingénieur|techni|mechan|elektr"),
]


def category(job: Job) -> str:
    """A rough field of work from the title, or else from the source's first tag."""
    for words in (job.title, *(job.source_payload.get("tags") or [])[:1]):
        for name, pattern in CATEGORIES:
            if re.search(pattern, words, re.IGNORECASE):
                return name
    return "other"


def groups(source: str, job: Job) -> dict[str, str]:
    levels = title_levels(job.title)
    length = len(job.description)
    return {
        "source": source,
        "category": category(job),
        "language": language(job.description),
        "seniority in the title": next(iter(levels)) if len(levels) == 1 else "none or unclear",
        "length": "under 3,000" if length < 3000 else "up to 6,000" if length <= 6000 else "longer",
    }


def balanced(candidates: dict[str, dict[str, str]], size: int, seed: int) -> list[str]:
    """Pick one at a time, always the posting whose groups are the furthest below their share.

    Shares follow the whole list, but small groups count as at least 5%, so a few of them
    are included. Any first part of the result is balanced too, so stopping early is fine.
    """
    totals = Counter(pair for traits in candidates.values() for pair in traits.items())
    weight = {pair: max(count / len(candidates), 0.05) for pair, count in totals.items()}
    remaining = list(candidates)
    random.Random(seed).shuffle(remaining)  # decides between equals
    taken: Counter[tuple[str, str]] = Counter()
    chosen: list[str] = []
    while remaining and len(chosen) < size:
        best = min(
            remaining,
            key=lambda key: sum(taken[pair] / weight[pair] for pair in candidates[key].items()),
        )
        remaining.remove(best)
        chosen.append(best)
        taken.update(candidates[best].items())
    return chosen


def composition(traits: Iterable[dict[str, str]]) -> dict[str, dict[str, int]]:
    table: dict[str, Counter[str]] = {}
    for row in traits:
        for name, value in row.items():
            table.setdefault(name, Counter())[value] += 1
    return {name: dict(counts.most_common()) for name, counts in table.items()}


def active_jobs(session: Session) -> dict[str, tuple[str, Job]]:
    rows = session.execute(
        select(Source.name, Job)
        .join(Source, Source.id == Job.source_id)
        .where(Job.status == "active", Job.duplicate_of_id.is_(None))
        .order_by(Job.id)
    )
    return {f"{source}:{job.external_id}": (source, job) for source, job in rows}


def held_out() -> frozenset[str]:
    """Keys that no extraction may touch: the package's reserved list, which copies
    HOLDOUT_PATH (tests check that). Raises instead of returning an empty set."""
    return reserved_keys()


def pilot_keys() -> set[str]:
    return {row["key"] for row in json.loads(SAMPLE_PATH.read_text())["postings"]}


def reserve(session: Session) -> dict[str, Any]:
    """A plain random sample, so that its scores estimate quality over the whole index."""
    jobs = active_jobs(session)
    seen_companies = {jobs[key][1].company_id for key in pilot_keys() if key in jobs}
    keys = [
        key
        for key, (_, job) in jobs.items()
        if job.extraction_hash is None and job.company_id not in seen_companies
    ]
    random.Random(SEED).shuffle(keys)
    chosen: dict[int | None, str] = {}
    for key in keys:
        chosen.setdefault(jobs[key][1].company_id, key)  # one per company
        if len(chosen) == HOLDOUT_SIZE:
            break
    return {
        "note": "Reserved for the final extraction evaluation in phase 7. Don't extract, read or "
        "label these before the rules, prompt and vocabulary are frozen. Random, one per company, "
        "and no company of the pilot. Limits: whole-index checks (title levels, contract types, "
        "truncation) and title-based search grading included these postings, so they are unseen by "
        "extraction, not by the whole project.",
        "seed": SEED,
        "dataset_version": results.dataset_version(session),
        "composition": composition(groups(*jobs[key]) for key in chosen.values()),
        "postings": sorted(chosen.values()),
    }


def make_plan(session: Session) -> dict[str, Any]:
    jobs = active_jobs(session)
    reserved = held_out()
    if not reserved:
        raise SystemExit("run `reserve` first, so that the plan can't contain the final test set")
    reserved_companies = {jobs[key][1].company_id for key in reserved if key in jobs}
    keys = [
        key
        for key, (_, job) in jobs.items()
        if job.extraction_hash is None and job.company_id not in reserved_companies
    ]
    random.Random(SEED).shuffle(keys)
    per_company: Counter[int | None] = Counter()
    candidates = {}
    for key in keys:
        company = jobs[key][1].company_id
        if per_company[company] < MAX_PER_COMPANY:
            per_company[company] += 1
            candidates[key] = groups(*jobs[key])
    chosen = balanced(candidates, PLAN_SIZE, SEED)
    return {
        "note": "Postings to extract after the pilot, in this order. No company of the final test "
        "set, at most two per company.",
        "seed": SEED,
        "dataset_version": results.dataset_version(session),
        "composition": composition(candidates[key] for key in chosen),
        "composition_of_all_candidates": composition(candidates.values()),
        "postings": chosen,
    }


# --- Running a batch ------------------------------------------------------------------


def pending(session: Session) -> list[tuple[str, Job]]:
    jobs = active_jobs(session)
    reserved = held_out()
    return [
        (key, jobs[key][1])
        for key in json.loads(PLAN_PATH.read_text())["postings"]
        if key in jobs and key not in reserved
        if jobs[key][1].extraction_hash != jobs[key][1].content_hash
    ]


class MeteredLLM(LLMClient, Protocol):
    """An LLM client that also knows how much of the quota is left."""

    @property
    def http(self) -> list[Any]: ...
    @property
    def requests_left(self) -> int | None: ...


def run_batch(session: Session, llm: MeteredLLM, size: int) -> dict[str, Any]:
    matcher = SkillMatcher(session)
    rows: list[dict[str, Any]] = []
    failures = 0
    stopped = "batch finished"
    for key, job in pending(session)[:size]:
        row: dict[str, Any] = {"key": key, "error": None}
        rows.append(row)
        try:
            outcome = extract_job(session, job, llm, matcher)
            session.commit()
        except (LLMError, StructuredOutputError) as exc:
            session.rollback()
            row["error"] = redact(f"{type(exc).__name__}: {exc}")[:300]
            failures += 1
            if isinstance(exc, LLMUnavailableError) or failures == MAX_FAILURES_IN_A_ROW:
                stopped = "the provider is unavailable or keeps rejecting requests"
                break
            continue
        failures = 0
        used = outcome.usage.input_tokens + outcome.usage.output_tokens
        row |= {"cache_hit": outcome.cache_hit, "tokens": used, "dropped": outcome.dropped}
        if llm.requests_left is not None and llm.requests_left <= RESERVED_REQUESTS:
            stopped = "only the reserved requests are left"
            break
        time.sleep(60 * used / TOKENS_PER_MINUTE)
    done = [row for row in rows if row["error"] is None]
    return {
        "model": llm.model,
        "stopped_because": stopped,
        "totals": {
            "extracted": len(done),
            "failed": len(rows) - len(done),
            "from_cache": sum(row["cache_hit"] for row in done),
            "tokens": sum(row["tokens"] for row in done),
            "requests": len(llm.http),
            "requests_left_today": llm.requests_left,
            "postings_left_in_plan": len(pending(session)),
        },
        "postings": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m jobmatch_ai.evals.backfill")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("reserve", help="set the final test set aside (once)")
    commands.add_parser("plan", help="choose the postings to extract (once)")
    commands.add_parser("status", help="show progress and today's allowance")
    batch = commands.add_parser("run", help="extract the next batch (uses API quota)")
    batch.add_argument("--limit", type=int, default=MAX_PER_DAY)
    args = parser.parse_args()

    with Session(get_engine()) as session:
        if args.command in ("reserve", "plan"):
            path = HOLDOUT_PATH if args.command == "reserve" else PLAN_PATH
            if path.exists():
                raise SystemExit(f"{path} exists and must stay fixed")
            content = reserve(session) if args.command == "reserve" else make_plan(session)
            path.write_text(json.dumps(content, indent=1, ensure_ascii=False) + "\n")
            print(f"wrote {path}: {len(content['postings'])} postings")
            print(json.dumps(content["composition"], indent=1, ensure_ascii=False))
            return

        allowed = allowance(*recent_use(session))
        left = len(pending(session))
        print(f"{left} postings left in the plan, {allowed} allowed now")
        if args.command == "status":
            print(f"at most {MAX_PER_DAY} a day: about {math.ceil(left / MAX_PER_DAY)} more days")
            return
        size = min(allowed, args.limit)
        if size <= 0 or left == 0:
            return
        with get_engine().connect() as lock:  # two batches at once would spend twice
            if not lock.scalar(select(func.pg_try_advisory_lock(EXTRACTION_LOCK))):
                raise SystemExit("another batch is running")
            llm = RecordingLLM(timeout=60.0, max_retries=2)
            report = results.stamp("extraction_backfill", **run_batch(session, llm, size))
        lines = [f"# Backfill batch: {report['generated_at']}", ""]
        lines += [f"Commit `{report['commit']}`. Stopped: {report['stopped_because']}.", ""]
        lines += results.table(["Measure", "Value"], [list(x) for x in report["totals"].items()])
        print("wrote", results.save(report, "\n".join(lines) + "\n"))
        print(json.dumps(report["totals"], indent=1))


if __name__ == "__main__":
    main()
