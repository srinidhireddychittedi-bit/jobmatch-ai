"""Command-line entry point for ingestion.

  uv run python -m jobmatch_ai.ingest seed-skills        # load the skill vocabulary
  uv run python -m jobmatch_ai.ingest sync               # sync every source that's due
  uv run python -m jobmatch_ai.ingest sync --source jobicy --force --no-llm
  uv run python -m jobmatch_ai.ingest rebuild            # re-apply changed rules, offline
  uv run python -m jobmatch_ai.ingest schedule --every 21600 --no-llm   # the worker's loop
  uv run python -m jobmatch_ai.ingest dead-letters list | retry --id 3 | retry --all

Scheduling: `sync` is a plain command that cron (or a host's cron feature) can run.
`schedule` is the same sync in a loop with a sleep, for the worker container
(docker-compose.prod.yml), so the production setup needs no cron of its own. Either way, each
source's min_sync_interval keeps us within its terms however often the schedule fires, and an
advisory lock makes a second sync that starts while one is running skip instead of overlap.
Jobicy asks for syncs away from minute 00 of the hour; with cron that is the schedule's job,
in the loop a run that would start in minute 00 (UTC) waits until minute 01.
Why not APScheduler or Celery? One loop and one lock are enough for one job every few hours,
and there is no extra service to run.

Stopping: SIGTERM (docker stop) lets the current source finish and stops before the next;
if the stop takes too long and the process is killed, the next run resumes from the
checkpoints (sync.py).

Exit code: 0 if every source succeeded or was skipped, 1 otherwise, so the
scheduler can alert on failures. A sync skipped because another one is running exits 0.
"""

import argparse
import logging
import signal
import sys
import threading
import time
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from jobmatch_ai.config import get_settings
from jobmatch_ai.db.models import IngestDeadLetter, Source
from jobmatch_ai.db.session import get_engine
from jobmatch_ai.ingest import deadletters
from jobmatch_ai.ingest.connectors import all_connectors, enabled_connectors
from jobmatch_ai.ingest.http import make_http_client
from jobmatch_ai.ingest.reserved import ReservedListError, reserved_keys
from jobmatch_ai.ingest.skills import sync_vocabulary
from jobmatch_ai.ingest.sync import (
    SyncDeps,
    SyncOptions,
    backfill_extractions,
    rebuild_jobs,
    sync_all,
    sync_lock,
)
from jobmatch_ai.llm.factory import make_embedder, make_llm
from jobmatch_ai.logging_config import configure_logging
from jobmatch_ai.metrics import flush_all

logger = logging.getLogger("jobmatch.ingest")

# The worker writes here when it expects to be checked again; its health check compares.
HEARTBEAT = Path("/tmp/jobmatch-worker-heartbeat")
LONGEST_RUN_SECONDS = 3 * 3600
# A sync also expires jobs older than JOBMATCH_JOB_MAX_AGE_DAYS, which would empty the demo.
DEMO_REFUSAL = ("JOBMATCH_DEMO_MODE is on: syncing and extraction are disabled, so the "
                "synthetic demo jobs stay as they are (docs/demo-mode.md)")  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m jobmatch_ai.ingest")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("seed-skills", help="load skills_vocabulary.json into the skills table")
    sync = commands.add_parser("sync", help="sync job sources")
    sync.add_argument("--source", action="append", help="only this source (repeatable)")
    sync.add_argument("--force", action="store_true", help="ignore the minimum sync interval")
    sync.add_argument("--no-llm", action="store_true", help="skip LLM extraction")
    sync.add_argument("--max-extractions", type=int, default=200, help="LLM calls per source")
    extract = commands.add_parser(
        "extract", help="run queued LLM extractions without fetching (catch-up / backfill)"
    )
    extract.add_argument("--max-per-source", type=int, default=50)
    extract.add_argument("--source", action="append", help="only this source (repeatable)")
    extract.add_argument("--token-budget", type=int, help="stop after using this many LLM tokens")
    commands.add_parser(
        "rebuild",
        help="load the vocabulary and recompute stored jobs after a rule change (offline)",
    )
    schedule = commands.add_parser("schedule", help="sync now and then every N seconds")
    schedule.add_argument("--every", type=int, default=6 * 3600, help="seconds between syncs")
    schedule.add_argument("--no-llm", action="store_true", help="skip LLM extraction")
    schedule.add_argument("--max-extractions", type=int, default=50, help="LLM calls per source")
    schedule.add_argument(
        "--cleanup", action="store_true", help="also delete data past its retention period"
    )
    letters = commands.add_parser("dead-letters", help="postings that kept failing")
    letter_commands = letters.add_subparsers(dest="action", required=True)
    letter_commands.add_parser("list", help="show them")
    retry = letter_commands.add_parser("retry", help="let the next sync try them again")
    which = retry.add_mutually_exclusive_group(required=True)
    which.add_argument("--id", type=int, action="append", help="one row (repeatable)")
    which.add_argument("--all", action="store_true", help="every dead posting")
    args = parser.parse_args(argv)

    settings = get_settings()
    configure_logging(settings.log_level)

    if settings.demo_mode and args.command == "extract":
        parser.error(DEMO_REFUSAL)
    if args.command == "extract" or (args.command == "sync" and not args.no_llm):
        try:
            reserved_keys()  # fail closed before anything is fetched or sent
        except ReservedListError as exc:
            parser.error(f"{exc}; extraction refused")
    if args.command == "schedule":
        return schedule_loop(args)
    if args.command == "sync":
        return run_sync(args.source, args.force, args.no_llm, args.max_extractions, parser)

    with Session(get_engine()) as session:
        if args.command == "dead-letters":
            return dead_letters(session, args)

        if args.command == "seed-skills":
            count = sync_vocabulary(session)
            session.commit()
            logger.info("skill vocabulary loaded", extra={"skills": count})
            return 0

        if args.command == "rebuild":
            logger.info("jobs rebuilt", extra={"changed": rebuild_jobs(session)})
            return 0

        if args.command == "extract":
            llm = make_llm(settings, purpose="extraction")
            if llm is None:
                parser.error("no LLM configured (set JOBMATCH_GROQ_API_KEY)")
            allowed = settings.job_sources
            sources = args.source if allowed is None else [
                name for name in (args.source or allowed) if name in allowed
            ]  # fmt: skip
            if sources == []:  # backfill_extractions reads an empty list as "all"
                parser.error("no enabled source to extract (JOBMATCH_JOB_SOURCES)")
            try:
                totals = backfill_extractions(
                    session,
                    llm,
                    args.max_per_source,
                    sources=sources,
                    token_budget=args.token_budget,
                )
            finally:
                flush_all()
            logger.info(
                "extraction backfill finished",
                extra={
                    "extracted": totals.extracted,
                    "cache_hits": totals.extraction_cache_hits,
                    "failed": totals.failed,
                    "input_tokens": totals.input_tokens,
                    "output_tokens": totals.output_tokens,
                    "cost_usd": float(totals.cost_usd),
                },
            )
            return 1 if totals.failed else 0
    raise AssertionError(f"unhandled command {args.command}")


def run_sync(
    sources: list[str] | None,
    force: bool,
    no_llm: bool,
    max_extractions: int,
    parser: argparse.ArgumentParser | None = None,
    should_stop: "threading.Event | None" = None,
) -> int:
    settings = get_settings()
    if settings.demo_mode:
        # The worker calls this every cycle: it logs and goes on waiting, rather than exiting
        # into a restart loop (its container restarts unless stopped).
        if parser:
            parser.error(DEMO_REFUSAL)
        logger.error(DEMO_REFUSAL)
        return 2
    connectors = enabled_connectors(settings.job_sources)
    if sources:
        unknown = set(sources) - {c.name for c in all_connectors()}
        disabled = set(sources) - unknown - {c.name for c in connectors}
        message = ""
        if unknown:
            message = f"unknown source(s): {', '.join(sorted(unknown))}"
        elif disabled:
            message = f"disabled by JOBMATCH_JOB_SOURCES: {', '.join(sorted(disabled))}"
        if message:
            if parser:
                parser.error(message)
            raise ValueError(message)
        connectors = [c for c in connectors if c.name in sources]

    with sync_lock(get_engine()) as acquired:
        if not acquired:
            logger.warning("another sync is running; this one is skipped")
            return 0
        with Session(get_engine()) as session, make_http_client() as http:
            deps = SyncDeps(
                http=http,
                llm=None if no_llm else make_llm(settings, purpose="extraction"),
                embedder=make_embedder(settings),
            )
            options = SyncOptions(
                force=force,
                max_extractions_per_source=max_extractions,
                max_age_days=settings.job_max_age_days,
            )
            if should_stop is not None:
                options.should_stop = should_stop.is_set
            try:
                report = sync_all(session, connectors, deps, options)
            finally:
                flush_all()  # LLM usage of this run, also after an error
            # Read the run statuses while the session is still open. (The original
            # project's first real run crashed here: after the session closed, the committed
            # IngestRun objects could no longer load their attributes.)
            failed = [run for run in report.runs if run.status == "failed"]
    return 1 if failed else 0


def write_heartbeat(deadline: float) -> None:
    """The time by which the worker should have written again (the health check reads it)."""
    try:
        HEARTBEAT.write_text(str(int(deadline)))
    except OSError:  # a read-only disk without /tmp: no health signal, but keep working
        logger.warning("could not write the worker heartbeat")


def seconds_until_past_minute_zero(now: float) -> float:
    """0 outside minute 00 of the hour (UTC), else the seconds until minute 01."""
    into_hour = now % 3600
    return 60 - into_hour if into_hour < 60 else 0.0


def schedule_loop(args: argparse.Namespace) -> int:
    """Sync, optionally clean up, sleep; until SIGTERM or SIGINT."""
    stop = threading.Event()

    def request_stop(signum: int, frame: object) -> None:
        logger.info("stop requested", extra={"signal": signum})
        stop.set()

    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)
    logger.info("worker started", extra={"every_s": args.every, "llm": not args.no_llm})
    while not stop.is_set():
        write_heartbeat(time.time() + LONGEST_RUN_SECONDS)
        if stop.wait(seconds_until_past_minute_zero(time.time())):
            break
        try:
            status = run_sync(None, False, args.no_llm, args.max_extractions, should_stop=stop)
            if args.cleanup and not stop.is_set():
                from jobmatch_ai.maintenance import cleanup

                with Session(get_engine()) as session:
                    cleanup(session)
        except Exception:
            # A database outage, for example. The worker stays up and tries again next time.
            logger.exception("scheduled run failed")
            status = 1
        logger.info("scheduled run finished", extra={"exit_code": status})
        write_heartbeat(time.time() + args.every + 600)
        stop.wait(args.every)
    logger.info("worker stopped")
    return 0


def dead_letters(session: Session, args: argparse.Namespace) -> int:
    if args.action == "retry":
        count = deadletters.retry(session, None if args.all else args.id)
        session.commit()
        print(f"{count} posting(s) will be tried again on the next sync.")
        return 0
    rows = session.execute(
        select(IngestDeadLetter, Source.name)
        .join(Source, Source.id == IngestDeadLetter.source_id)
        .order_by(IngestDeadLetter.last_failed_at.desc())
    ).all()
    for letter, source in rows:
        state = "dead" if letter.dead_at else f"retrying ({letter.attempts})"
        print(f"{letter.id}\t{source}\t{letter.task}\t{letter.external_id}\t{state}\t"
              f"{letter.last_failed_at:%Y-%m-%d %H:%M}\t{letter.error[:120]}")  # fmt: skip
    if not rows:
        print("No dead letters.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
