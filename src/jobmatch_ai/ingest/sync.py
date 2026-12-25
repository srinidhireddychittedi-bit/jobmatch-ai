"""The idempotent sync job: keeps the jobs index in step with every source.

For each source:
  1. Skip if synced more recently than the source's terms allow.
  2. Fetch the current listing (with retries).
  3. Upsert jobs by (source_id, external_id). content_hash tells new /
     changed / unchanged apart; unchanged jobs cost nothing.
  4. Expire jobs missing from the listing, but only if the fetch was
     complete and not suspiciously small (a half-broken API response must
     not wipe out the index).
  5. LLM extraction for jobs whose content changed (cached by content_hash, capped per run).
  6. Embed jobs whose embedding is missing or stale.
  7. Mark cross-source duplicates.
Then, once for all sources: expire jobs past expires_at or too old.

"Idempotent" means running it twice in a row changes nothing the second
time: no new rows, no LLM calls, no embedding work (tested).

Checkpoints: each step commits before the next starts and records itself in
`ingest_runs.stage`. Steps 5 and 6 find their work with a query ("jobs whose
extraction_hash / embedding hash differs from content_hash"), and step 7 re-checks every job
embedded since the source's last successful run, not only this run's. So if a sync is killed
halfway, the next run picks up what's left: nothing is lost and nothing is stored twice.
The run that was killed stays 'running' until the next sync marks it 'abandoned'.

Only one sync may run at a time (`sync_lock`, a PostgreSQL advisory lock). Postings that fail
the same step again and again go to the dead-letter table (deadletters.py).
"""

import logging
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import httpx
from sqlalchemy import Engine, and_, func, literal, or_, select, text, tuple_, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from jobmatch_ai.db.models import Company, IngestRun, Job, JobEmbedding, JobSkill, Source
from jobmatch_ai.db.queries import run_query
from jobmatch_ai.ingest import deadletters
from jobmatch_ai.ingest.connectors.base import Connector, RawJob
from jobmatch_ai.ingest.enrich import (
    JobValues,
    build_job_values,
    embedding_text,
    payload_to_raw,
    raw_content_hash,
)
from jobmatch_ai.ingest.extraction import ExtractionOutcome, cached_extraction, extract
from jobmatch_ai.ingest.http import SourceFetchError
from jobmatch_ai.ingest.reserved import reserved_keys
from jobmatch_ai.ingest.skills import SkillMatcher, sync_vocabulary
from jobmatch_ai.ingest.text import (
    normalize_company_name,
    normalize_location,
    normalize_title,
    title_overlap,
)
from jobmatch_ai.llm.base import LLMClient, LLMError, LLMUnavailableError, MalformedOutputError
from jobmatch_ai.llm.embeddings import Embedder
from jobmatch_ai.llm.pricing import estimate_cost_usd
from jobmatch_ai.llm.structured import StructuredOutputError

logger = logging.getLogger(__name__)

# Jobs embedded per commit. Memory is bounded by the embedder's own batch size
# (JOBMATCH_EMBEDDING_BATCH_SIZE), not by this.
EMBED_COMMIT_EVERY = 64

# Held by a backfill batch and by a rebuild, so that they never change the same jobs at once.
EXTRACTION_LOCK = 20261220
# Held by a sync for its whole length: a scheduled run and a manual one never overlap.
SYNC_LOCK = 20261223

# Below this, two titles name different jobs however similar their descriptions are.
# In the first real sync, every cross-source pair with similarity >= 0.95 but unlike
# titles was a false match: one company's postings share most of their text.
MIN_TITLE_OVERLAP = 0.5

# Stop calling an LLM provider that is down, rate-limiting us or rejecting our key.
MAX_CONSECUTIVE_LLM_OUTAGES = 3


def utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass
class SyncDeps:
    """Everything the sync talks to, passed in so tests can supply fakes."""

    http: httpx.Client
    llm: LLMClient | None  # None -> skip LLM extraction (rules and tags still apply)
    embedder: Embedder
    now: Callable[[], datetime] = utc_now


@dataclass
class SyncOptions:
    force: bool = False  # ignore the per-source minimum interval
    max_extractions_per_source: int = 200  # cost cap per run
    max_age_days: int = 60
    token_budget: int | None = None  # stop extraction once a run has used this many tokens
    # More "source:external_id" never to extract, besides the reserved list (always applied).
    do_not_extract: frozenset[str] = frozenset()
    # Skip "missing -> expired" if a complete fetch returned fewer than this
    # share of the jobs we currently hold as active for that source.
    expire_guard_ratio: float = 0.5
    # Cosine similarity above which two same-company postings count as the same job.
    # A starting guess, to be tuned against labelled pairs (Phase 7).
    dedup_similarity: float = 0.95
    # Asked between sources; True stops the sync there (the worker sets it on SIGTERM).
    should_stop: Callable[[], bool] = lambda: False


@dataclass
class SyncReport:
    runs: list[IngestRun] = field(default_factory=list)
    stale_expired: int = 0


# --- Entry points ------------------------------------------------------------------


@contextmanager
def sync_lock(engine: Engine) -> Iterator[bool]:
    """Yields True if this process may sync now, False if another sync holds the lock.

    A session-level advisory lock on a connection of its own, held until the block ends. If
    the process dies, PostgreSQL drops the connection and with it the lock, so a killed worker
    can never leave the lock stuck.
    """
    with engine.connect() as connection:
        acquired = bool(connection.execute(select(func.pg_try_advisory_lock(SYNC_LOCK))).scalar())
        connection.commit()
        try:
            yield acquired
        finally:
            if acquired:
                connection.execute(select(func.pg_advisory_unlock(SYNC_LOCK)))
                connection.commit()


def mark_abandoned_runs(session: Session, now: datetime) -> int:
    """Runs still 'running' when a new sync starts were stopped from outside (killed process,
    restarted machine). Only call this while holding SYNC_LOCK: then no run is really going."""
    result = session.execute(
        update(IngestRun)
        .where(IngestRun.status == "running")
        .values(
            status="abandoned", finished_at=now, error="the process stopped before the run finished"
        )
    )
    session.commit()
    return result.rowcount  # type: ignore[attr-defined, no-any-return]


def sync_all(
    session: Session, connectors: Sequence[Connector], deps: SyncDeps, options: SyncOptions
) -> SyncReport:
    """Sync every source. The caller holds `sync_lock` (the CLI does)."""
    report = SyncReport()
    abandoned = mark_abandoned_runs(session, deps.now())
    if abandoned:
        logger.warning("marked interrupted runs as abandoned", extra={"count": abandoned})
    for connector in connectors:
        if options.should_stop():
            logger.info("stop requested; remaining sources wait for the next run")
            break
        # One source failing must not stop the others.
        report.runs.append(sync_source(session, connector, deps, options))

    expired = run_query(
        session, "expire_stale_jobs", now=deps.now(), max_age_days=options.max_age_days
    )
    report.stale_expired = len(expired)
    release_duplicates_of_expired(session)
    session.commit()
    logger.info("stale jobs expired", extra={"count": report.stale_expired})
    return report


def sync_source(
    session: Session, connector: Connector, deps: SyncDeps, options: SyncOptions
) -> IngestRun:
    now = deps.now()
    source = ensure_source(session, connector)

    if (
        not options.force
        and source.last_synced_at is not None
        and now - source.last_synced_at < connector.min_sync_interval
    ):
        run = IngestRun(source_id=source.id, status="skipped", started_at=now, finished_at=now)
        session.add(run)
        session.commit()
        logger.info("source skipped: synced recently", extra={"source": connector.name})
        return run

    run = IngestRun(source_id=source.id, status="running", started_at=now)
    session.add(run)
    session.commit()  # the run is visible (status=running) while it works

    try:
        try:
            result = connector.fetch(deps.http)
        except SourceFetchError as exc:
            # Nothing was fetched, so nothing is expired: an outage at the
            # source must never look like "all jobs were removed".
            return _finish(session, run, deps, status="failed", error=str(exc))
        except Exception as exc:
            # The source changed its format. External data can break in ways we
            # didn't foresee, and that must not stop the other sources.
            logger.exception("unexpected source response", extra={"source": connector.name})
            error = f"unexpected response: {type(exc).__name__}: {exc}"
            return _finish(session, run, deps, status="failed", error=error)

        run.fetched = len(result.jobs) + result.skipped
        run.failed = result.skipped
        run.complete_listing = result.complete
        checkpoint(session, run, "fetched")
        matcher = SkillMatcher(session)

        upsert_jobs(session, source, result.jobs, run, matcher, now, options.max_age_days)
        checkpoint(session, run, "stored")

        if result.complete:
            seen = {raw.external_id for raw in result.jobs}
            run.expired = expire_missing(session, source, seen, now, options.expire_guard_ratio)
            checkpoint(session, run, "expired")

        extract_pending(session, source, deps.llm, matcher, run, options)
        checkpoint(session, run, "extracted")
        embedded_ids = embed_pending(session, source, deps.embedder, run, now)
        checkpoint(session, run, "embedded")
        to_check = sorted(
            set(embedded_ids) | set(unchecked_since_last_success(session, source, deps.embedder))
        )
        run.duplicates = mark_duplicates(
            session, to_check, deps.embedder.model_name, options.dedup_similarity
        )
        checkpoint(session, run, "deduplicated")

        source.last_synced_at = now
        return _finish(session, run, deps, status="succeeded")
    except Exception as exc:
        # Unexpected bug or DB error: record it on the run, then re-raise so
        # it's loud. sync_all doesn't catch it -> the CLI exits non-zero.
        session.rollback()
        _finish(session, run, deps, status="failed", error=f"{type(exc).__name__}: {exc}")
        raise


def checkpoint(session: Session, run: IngestRun, stage: str) -> None:
    """Commit the finished step and say so on the run."""
    run.stage = stage
    session.commit()


def unchecked_since_last_success(session: Session, source: Source, embedder: Embedder) -> list[int]:
    """Jobs of this source embedded after its last successful run started.

    A successful run checked everything it embedded for duplicates. Anything embedded later
    by a run that then died before its duplicate check is found here.
    """
    last_success = session.scalar(
        select(func.max(IngestRun.started_at)).where(
            IngestRun.source_id == source.id, IngestRun.status == "succeeded"
        )
    )
    statement = (
        select(Job.id)
        .join(JobEmbedding, JobEmbedding.job_id == Job.id)
        .where(
            Job.source_id == source.id,
            Job.status == "active",
            Job.duplicate_of_id.is_(None),
            JobEmbedding.model_name == embedder.model_name,
        )
    )
    if last_success is not None:
        statement = statement.where(JobEmbedding.embedded_at > last_success)
    return list(session.scalars(statement))


def add_cost(run: IngestRun, cost_usd: float) -> None:
    # Decimal, matching the NUMERIC column: summing floats drifts by fractions of a cent.
    run.cost_usd = (run.cost_usd or Decimal(0)) + Decimal(str(cost_usd))


def _finish(
    session: Session, run: IngestRun, deps: SyncDeps, *, status: str, error: str | None = None
) -> IngestRun:
    run.status = status
    run.error = error
    run.finished_at = deps.now()
    session.commit()
    log = logger.warning if status == "failed" else logger.info
    log(
        "source sync finished",
        extra={
            "source_id": run.source_id,
            "status": status,
            "error": error,
            "fetched": run.fetched,
            "new": run.new,
            "updated": run.updated,
            "unchanged": run.unchanged,
            "expired": run.expired,
            "duplicates": run.duplicates,
            "extracted": run.extracted,
            "extraction_cache_hits": run.extraction_cache_hits,
            "embedded": run.embedded,
            "failed": run.failed,
            "input_tokens": run.input_tokens,
            "output_tokens": run.output_tokens,
            "cost_usd": float(run.cost_usd or 0),
        },
    )
    return run


# --- Steps ----------------------------------------------------------------------------


def ensure_source(session: Session, connector: Connector) -> Source:
    source = session.scalar(select(Source).where(Source.name == connector.name))
    if source is None:
        source = Source(name=connector.name, base_url=connector.base_url)
        session.add(source)
    # Keep terms and attribution in step with the code on every run.
    source.base_url = connector.base_url
    source.terms_url = connector.terms_url
    source.attribution = connector.attribution
    session.flush()
    return source


def get_or_create_company(session: Session, name: str, cache: dict[str, int]) -> int | None:
    normalized = normalize_company_name(name)
    if not normalized:
        return None
    if normalized not in cache:
        # INSERT ... ON CONFLICT DO NOTHING, then SELECT: correct even if
        # another process inserted the same company a moment ago.
        session.execute(
            insert(Company)
            .values(name=name, normalized_name=normalized)
            .on_conflict_do_nothing(index_elements=[Company.normalized_name])
        )
        company_id = session.scalar(select(Company.id).where(Company.normalized_name == normalized))
        assert company_id is not None
        cache[normalized] = company_id
    return cache[normalized]


def upsert_jobs(
    session: Session,
    source: Source,
    raw_jobs: list[RawJob],
    run: IngestRun,
    matcher: SkillMatcher,
    now: datetime,
    max_age_days: int,
) -> None:
    # A listing can contain the same posting twice (pages shift while we
    # paginate). Keep the first copy.
    unique: dict[str, RawJob] = {}
    for raw in raw_jobs:
        unique.setdefault(raw.external_id, raw)

    existing = {
        job.external_id: job
        for job in session.scalars(
            select(Job).where(Job.source_id == source.id, Job.external_id.in_(list(unique)))
        )
    }
    companies: dict[str, int] = {}
    letters = deadletters.load(session, source.id, "store")

    for raw in unique.values():
        content_hash = raw_content_hash(raw)
        if deadletters.is_dead(letters, raw.external_id, content_hash):
            run.skipped_dead += 1
            continue
        try:
            # A savepoint per job: one malformed posting rolls back only itself.
            with session.begin_nested():
                _upsert_one(
                    session,
                    source,
                    raw,
                    existing.get(raw.external_id),
                    run,
                    matcher,
                    now,
                    companies,
                    max_age_days,
                )
        except Exception as exc:
            run.failed += 1
            # The rollback may have undone a company insert whose id we cached.
            companies.clear()
            logger.exception(
                "failed to store job", extra={"source": source.name, "external_id": raw.external_id}
            )
            deadletters.record_failure(
                session, source.id, "store", raw.external_id, content_hash,
                f"{type(exc).__name__}: {exc}", now,
            )  # fmt: skip
        else:
            if raw.external_id in letters:
                deadletters.record_success(session, source.id, "store", raw.external_id)


def is_stale(job: Job, now: datetime, max_age_days: int) -> bool:
    """The same rule as expire_stale_jobs.sql. Without this check, an old job that is
    still listed would be reactivated and expired again on every sync."""
    if job.expires_at is not None:
        return job.expires_at < now
    return job.posted_at is not None and job.posted_at < now - timedelta(days=max_age_days)


def _upsert_one(
    session: Session,
    source: Source,
    raw: RawJob,
    job: Job | None,
    run: IngestRun,
    matcher: SkillMatcher,
    now: datetime,
    companies: dict[str, int],
    max_age_days: int,
) -> None:
    if not raw.url.startswith(("https://", "http://")):
        # This becomes a link users click, so "javascript:" and the like are refused.
        raise ValueError("job URL must be http(s)")
    new_hash = raw_content_hash(raw)

    if job is not None and job.content_hash == new_hash:
        if job.status == "expired" and not is_stale(job, now, max_age_days):
            job.status = "active"  # it's back in the listing: reactivate
            run.updated += 1
        else:
            run.unchanged += 1
        return

    # New or changed. If this exact content was extracted before, reuse it for free.
    extraction = cached_extraction(session, raw)
    values = build_job_values(raw, extraction, source.name)
    company_id = get_or_create_company(session, raw.company_name, companies)

    if job is None:
        job = Job(source_id=source.id, external_id=raw.external_id, **values.columns)
        session.add(job)
        run.new += 1
    else:
        for column, value in values.columns.items():
            setattr(job, column, value)
        job.status = "active"
        job.duplicate_of_id = None  # content changed: re-check for duplicates
        run.updated += 1
    job.company_id = company_id
    job.extraction_hash = new_hash if extraction is not None else None
    if extraction is not None:
        run.extraction_cache_hits += 1
    session.flush()  # assigns job.id for new rows
    replace_job_skills(session, job.id, values, matcher)


def replace_job_skills(
    session: Session, job_id: int, values: JobValues, matcher: SkillMatcher
) -> bool:
    """Store the job's skills. Returns False, and writes nothing, if they are already right."""
    skills: dict[int, bool] = {}  # skill_id -> required
    for name in values.required_skills:
        skills.update(dict.fromkeys(matcher.match(name), True))
    for name in values.optional_skills:
        for skill_id in matcher.match(name):
            skills.setdefault(skill_id, False)  # never downgrade a required skill

    stored = session.execute(
        select(JobSkill.skill_id, JobSkill.required).where(JobSkill.job_id == job_id)
    )
    if {skill_id: required for skill_id, required in stored} == skills:
        return False
    session.query(JobSkill).filter(JobSkill.job_id == job_id).delete()
    session.add_all(
        JobSkill(job_id=job_id, skill_id=skill_id, required=required)
        for skill_id, required in skills.items()
    )
    return True


def expire_missing(
    session: Session, source: Source, seen: set[str], now: datetime, guard_ratio: float
) -> int:
    active = session.execute(
        select(Job.id, Job.external_id).where(Job.source_id == source.id, Job.status == "active")
    ).all()
    if active and len(seen) < guard_ratio * len(active):
        logger.warning(
            "fetched far fewer jobs than are active; not expiring missing jobs",
            extra={"source": source.name, "fetched": len(seen), "active": len(active)},
        )
        return 0
    missing = [row.id for row in active if row.external_id not in seen]
    if missing:
        session.execute(
            update(Job).where(Job.id.in_(missing)).values(status="expired", updated_at=now)
        )
    return len(missing)


def release_duplicates_of_expired(session: Session) -> None:
    """If the original of a duplicate expires, show the duplicate again."""
    session.execute(
        text(
            "UPDATE jobs SET duplicate_of_id = NULL "
            "WHERE duplicate_of_id IN (SELECT id FROM jobs WHERE status = 'expired')"
        )
    )


def extract_job(
    session: Session, job: Job, llm: LLMClient, matcher: SkillMatcher
) -> ExtractionOutcome:
    """Extract one stored job and update its row and skills. The caller commits."""
    raw = payload_to_raw(job.source_payload)
    outcome = extract(session, llm, raw)
    source = session.get_one(Source, job.source_id)
    values = build_job_values(raw, outcome.extraction, source.name)
    for column, value in values.columns.items():
        setattr(job, column, value)
    job.extraction_hash = job.content_hash
    replace_job_skills(session, job.id, values, matcher)
    return outcome


def extract_pending(
    session: Session,
    source: Source,
    llm: LLMClient | None,
    matcher: SkillMatcher,
    run: IngestRun,
    options: SyncOptions,
) -> None:
    if llm is None:
        return
    # Every extraction passes here, so the reserved evaluation postings are excluded here too;
    # if their list can't be read, this raises instead of extracting them (ingest/reserved.py).
    excluded = options.do_not_extract | reserved_keys()
    letters = deadletters.load(session, source.id, "extract")
    dead = [(key, content_hash) for key, (content_hash, is_dead) in letters.items() if is_dead]
    pending = session.scalars(
        select(Job)
        .where(
            Job.source_id == source.id,
            Job.status == "active",
            (literal(f"{source.name}:") + Job.external_id).not_in(excluded),
            or_(Job.extraction_hash.is_(None), Job.extraction_hash != Job.content_hash),
            # Dead for this content; changed content is tried again.
            tuple_(Job.external_id, Job.content_hash).not_in(dead),
        )
        .order_by(Job.posted_at.desc().nulls_last())  # newest first, if the cap cuts in
        .limit(options.max_extractions_per_source)
    ).all()

    outages = 0
    for job in pending:
        if options.token_budget is not None:
            used = run.input_tokens + run.output_tokens
            if used >= options.token_budget:
                logger.info("token budget reached", extra={"tokens": used})
                break
        try:
            outcome = extract_job(session, job, llm, matcher)
        except (LLMError, StructuredOutputError) as exc:
            run.failed += 1
            if isinstance(exc, StructuredOutputError):  # tokens were still spent
                run.input_tokens += exc.usage.input_tokens
                run.output_tokens += exc.usage.output_tokens
                add_cost(run, estimate_cost_usd(llm.model, exc.usage))
            logger.warning("extraction failed", extra={"job_id": job.id, "error": str(exc)})
            if isinstance(exc, (StructuredOutputError, MalformedOutputError)):
                # The provider answered, but not usably: this posting's fault, not an outage.
                if deadletters.record_failure(
                    session, source.id, "extract", job.external_id, job.content_hash,
                    f"{type(exc).__name__}: {exc}", utc_now(),
                ):  # fmt: skip
                    logger.warning("posting moved to dead letters", extra={"job_id": job.id})
                session.commit()
            outages = outages + 1 if isinstance(exc, LLMUnavailableError) else 0
            if outages == MAX_CONSECUTIVE_LLM_OUTAGES:
                # The rest stay queued (extraction_hash is unset) for the next run.
                logger.error("LLM provider unavailable; stopping extraction for this run")
                break
            continue
        outages = 0

        if outcome.cache_hit:
            run.extraction_cache_hits += 1
        else:
            run.extracted += 1
        run.input_tokens += outcome.usage.input_tokens
        run.output_tokens += outcome.usage.output_tokens
        add_cost(run, outcome.cost_usd)
        if job.external_id in letters:
            deadletters.record_success(session, source.id, "extract", job.external_id)
        session.commit()  # checkpoint: finished (and paid-for) work survives a crash


def backfill_extractions(
    session: Session,
    llm: LLMClient,
    max_per_source: int,
    *,
    sources: Sequence[str] | None = None,
    token_budget: int | None = None,
    do_not_extract: frozenset[str] = frozenset(),
) -> IngestRun:
    """Run queued LLM extractions for every source, without fetching anything.

    For catching up after rate limits, or after bumping PROMPT_VERSION. The
    returned IngestRun is only a holder for the counters: it is never added
    to the session, because no source was synced.
    """
    totals = IngestRun(
        extracted=0, extraction_cache_hits=0, failed=0, input_tokens=0, output_tokens=0,
        cost_usd=Decimal(0),
    )  # fmt: skip
    matcher = SkillMatcher(session)
    options = SyncOptions(
        max_extractions_per_source=max_per_source,
        token_budget=token_budget,
        do_not_extract=do_not_extract,
    )
    statement = select(Source).order_by(Source.id)
    if sources:
        statement = statement.where(Source.name.in_(sources))
    for source in session.scalars(statement):
        extract_pending(session, source, llm, matcher, totals, options)
    return totals


def rebuild_jobs(session: Session) -> int:
    """Load the skill vocabulary, then recompute every job's derived columns and skills from its
    stored source record and cached extraction. For after a rule or the vocabulary changed: no
    network, no LLM. Returns the jobs changed.

    All in one transaction: after an error, vocabulary and jobs are as they were before.
    """
    if not session.scalar(select(func.pg_try_advisory_xact_lock(EXTRACTION_LOCK))):
        raise RuntimeError("a backfill batch or another rebuild is running; try again later")
    sync_vocabulary(session)
    sources = {source.id: source.name for source in session.scalars(select(Source))}
    matcher = SkillMatcher(session)
    changed = 0
    for job in session.scalars(select(Job).order_by(Job.id)):
        raw = payload_to_raw(job.source_payload)
        extraction = cached_extraction(session, raw)
        values = build_job_values(raw, extraction, sources[job.source_id])
        values.columns["extraction_hash"] = job.content_hash if extraction else None
        differences = {k: v for k, v in values.columns.items() if getattr(job, k) != v}
        for column, value in differences.items():
            setattr(job, column, value)
        skills_changed = replace_job_skills(session, job.id, values, matcher)
        changed += bool(differences) or skills_changed
    session.commit()
    return changed


def embed_pending(
    session: Session, source: Source, embedder: Embedder, run: IngestRun, now: datetime
) -> list[int]:
    """Embed active jobs whose embedding is missing or older than their content."""
    rows = session.execute(
        select(Job.id, Job.title, Job.location, Job.description, Job.content_hash, Company.name)
        .outerjoin(Company, Company.id == Job.company_id)
        .outerjoin(
            JobEmbedding,
            and_(JobEmbedding.job_id == Job.id, JobEmbedding.model_name == embedder.model_name),
        )
        .where(
            Job.source_id == source.id,
            Job.status == "active",
            or_(JobEmbedding.job_id.is_(None), JobEmbedding.content_hash != Job.content_hash),
        )
        .order_by(Job.id)
    ).all()

    embedded: list[int] = []
    for start in range(0, len(rows), EMBED_COMMIT_EVERY):
        batch = rows[start : start + EMBED_COMMIT_EVERY]
        vectors = embedder.embed_documents(
            [embedding_text(r.title, r.name or "", r.location, r.description) for r in batch]
        )
        for row, vector in zip(batch, vectors, strict=True):
            statement = insert(JobEmbedding).values(
                job_id=row.id,
                model_name=embedder.model_name,
                embedding=vector,
                content_hash=row.content_hash,
                embedded_at=now,
            )
            session.execute(
                statement.on_conflict_do_update(
                    index_elements=[JobEmbedding.job_id, JobEmbedding.model_name],
                    set_={
                        "embedding": statement.excluded.embedding,
                        "content_hash": statement.excluded.content_hash,
                        "embedded_at": statement.excluded.embedded_at,
                    },
                )
            )
            embedded.append(row.id)
        run.embedded += len(batch)
        session.commit()
    return embedded


def mark_duplicates(session: Session, job_ids: list[int], model_name: str, threshold: float) -> int:
    """Mark postings that are the same job as an active job on another source.

    Same company is required. Then either the normalised titles match, or the
    embeddings are nearly identical and the titles share at least half their words.
    Location must match too, unless both are remote (remote boards describe
    location too differently to compare).
    The newer posting (higher id) points at the older one.
    """
    marked = 0
    for job_id in job_ids:
        job = session.get(Job, job_id)
        if job is None or job.status != "active" or job.company_id is None or job.duplicate_of_id:
            continue
        own = session.get(JobEmbedding, (job.id, model_name))
        if own is None:
            continue
        candidates = session.execute(
            select(
                Job.id,
                Job.title,
                Job.location,
                Job.remote_type,
                (1 - JobEmbedding.embedding.cosine_distance(own.embedding)).label("similarity"),
            )
            .join(
                JobEmbedding,
                and_(JobEmbedding.job_id == Job.id, JobEmbedding.model_name == model_name),
            )
            .where(
                Job.company_id == job.company_id,
                Job.source_id != job.source_id,
                Job.status == "active",
                Job.duplicate_of_id.is_(None),
                Job.id != job.id,
            )
            .order_by(Job.id)
        ).all()

        for candidate in candidates:
            both_remote = job.remote_type == "remote" and candidate.remote_type == "remote"
            same_place = both_remote or (
                normalize_location(job.location) == normalize_location(candidate.location)
            )
            same_title = normalize_title(job.title) == normalize_title(candidate.title)
            same_content = (
                candidate.similarity >= threshold
                and title_overlap(job.title, candidate.title) >= MIN_TITLE_OVERLAP
            )
            if same_place and (same_title or same_content):
                original_id, duplicate_id = sorted((job.id, candidate.id))
                session.execute(
                    update(Job).where(Job.id == duplicate_id).values(duplicate_of_id=original_id)
                )
                marked += 1
                break
    session.commit()
    return marked
