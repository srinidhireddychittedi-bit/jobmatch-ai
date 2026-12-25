"""Phase 8A ingestion reliability, against real Postgres with simulated sources, LLM and
embedder: no overlapping runs, resuming after a crash, dead letters and their retry, outages
and rate limits, and the worker's loop. No network: sources are fakes or httpx mock transports.
"""

import argparse
import signal
import threading
from datetime import timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

import jobmatch_ai.ingest.__main__ as cli
from jobmatch_ai.db.models import IngestDeadLetter, IngestRun, Job, JobEmbedding, Source
from jobmatch_ai.ingest import deadletters
from jobmatch_ai.ingest.connectors.base import Connector, FetchResult
from jobmatch_ai.ingest.http import get_json
from jobmatch_ai.ingest.sync import (
    SYNC_LOCK,
    SyncDeps,
    SyncOptions,
    mark_abandoned_runs,
    sync_all,
    sync_lock,
    sync_source,
)
from jobmatch_ai.llm.base import LLMUnavailableError
from tests.factories import NOW, make_raw
from tests.fakes import FakeConnector, FakeEmbedder, FakeLLM, extraction_json, unit_vector

FORCE = SyncOptions(force=True)


def deps(llm: FakeLLM | None = None, embedder: Any = None) -> SyncDeps:
    return SyncDeps(http=httpx.Client(), llm=llm, embedder=embedder or FakeEmbedder(),
                    now=lambda: NOW)  # fmt: skip


def count(db: Session, model: Any) -> int:
    return db.scalar(select(func.count()).select_from(model)) or 0


# --- Only one sync at a time -------------------------------------------------------------


def test_a_second_sync_cannot_start_while_one_holds_the_lock(engine: Engine) -> None:
    with sync_lock(engine) as first, sync_lock(engine) as second:
        assert (first, second) == (True, False)
    with sync_lock(engine) as again:  # released when the first one ended
        assert again is True


def test_the_lock_is_released_when_the_holder_disappears(engine: Engine) -> None:
    """A killed worker's connection closes, and PostgreSQL drops its lock with it."""
    holder = engine.connect()
    holder.execute(select(func.pg_try_advisory_lock(SYNC_LOCK)))
    with sync_lock(engine) as acquired:
        assert acquired is False
    holder.invalidate()  # the connection is gone, as when the process dies
    holder.close()
    with sync_lock(engine) as acquired:
        assert acquired is True


def test_a_skipped_overlapping_sync_exits_0_and_touches_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = FakeConnector(jobs=[make_raw()])
    monkeypatch.setattr(cli, "sync_lock", lambda engine: _Held())
    monkeypatch.setattr(cli, "get_engine", lambda: None)
    monkeypatch.setattr(cli, "all_connectors", lambda: [source])

    assert cli.main(["sync", "--no-llm"]) == 0
    assert source.fetch_count == 0


class _Held:
    def __enter__(self) -> bool:
        return False

    def __exit__(self, *args: object) -> None:
        return None


# --- Resuming after a crash ----------------------------------------------------------------


class CrashingEmbedder(FakeEmbedder):
    """Fails on the first batch, as if the process died while embedding."""

    def __init__(self, crashes: int = 1, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.crashes = crashes

    def embed_documents(self, texts: Any) -> list[list[float]]:
        if self.crashes:
            self.crashes -= 1
            raise RuntimeError("killed")
        return super().embed_documents(texts)


def test_a_crash_after_storing_loses_nothing_and_duplicates_nothing(db: Session) -> None:
    source = FakeConnector(jobs=[make_raw(external_id=str(i), description_html=f"<p>{i}</p>")
                                 for i in range(5)])  # fmt: skip
    with pytest.raises(RuntimeError):
        sync_source(db, source, deps(embedder=CrashingEmbedder()), FORCE)
    crashed = db.scalars(select(IngestRun)).one()
    assert (crashed.status, crashed.stage) == ("failed", "extracted")  # stored, not embedded
    assert count(db, Job) == 5 and count(db, JobEmbedding) == 0

    run = sync_source(db, source, deps(), FORCE)

    assert (run.status, run.stage) == ("succeeded", "deduplicated")
    assert (run.new, run.unchanged, run.embedded) == (0, 5, 5)
    assert count(db, Job) == 5 and count(db, JobEmbedding) == 5


def test_duplicates_are_checked_for_jobs_embedded_by_a_run_that_died(
    db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The duplicate check used to look only at what the current run embedded."""
    same = unit_vector(384, 3)
    embedder = FakeEmbedder(pinned={"Data Engineer": same})
    first = FakeConnector("first", jobs=[make_raw(external_id="a", title="Data Engineer")])
    second = FakeConnector("second", jobs=[make_raw(external_id="b", title="Data Engineer")])
    sync_source(db, first, deps(embedder=embedder), FORCE)

    import jobmatch_ai.ingest.sync as sync_module

    original = sync_module.mark_duplicates
    monkeypatch.setattr(sync_module, "mark_duplicates",
                        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("killed")))  # fmt: skip
    with pytest.raises(RuntimeError):
        sync_source(db, second, deps(embedder=embedder), FORCE)  # embedded, never checked
    monkeypatch.setattr(sync_module, "mark_duplicates", original)

    run = sync_source(db, second, deps(embedder=embedder), FORCE)  # nothing new to embed

    assert run.embedded == 0
    assert run.duplicates == 1
    jobs = {job.external_id: job for job in db.scalars(select(Job))}
    assert jobs["b"].duplicate_of_id == jobs["a"].id


def test_runs_left_running_by_a_killed_process_are_marked_abandoned(db: Session) -> None:
    source = db.scalars(select(Source)).first()
    if source is None:
        source = Source(name="s", base_url="https://s.example")
        db.add(source)
        db.flush()
    db.add(IngestRun(source_id=source.id, status="running", started_at=NOW - timedelta(hours=2)))
    db.flush()

    assert mark_abandoned_runs(db, NOW) == 1

    run = db.scalars(select(IngestRun)).one()
    assert run.status == "abandoned" and run.finished_at == NOW and run.error


def test_a_stop_request_ends_the_sync_between_sources(db: Session) -> None:
    sources = [FakeConnector("one", jobs=[make_raw()]), FakeConnector("two", jobs=[make_raw()])]
    stop = threading.Event()
    options = SyncOptions(force=True, should_stop=stop.is_set)
    original_fetch = sources[0].fetch

    def fetch_then_stop(client: httpx.Client) -> FetchResult:
        stop.set()  # SIGTERM arrives while the first source syncs
        return original_fetch(client)

    sources[0].fetch = fetch_then_stop  # type: ignore[method-assign]

    report = sync_all(db, sources, deps(), options)

    assert [run.status for run in report.runs] == ["succeeded"]
    assert sources[1].fetch_count == 0


# --- Dead letters --------------------------------------------------------------------------


def test_a_posting_that_keeps_failing_is_dead_lettered_then_skipped(db: Session) -> None:
    bad = make_raw(external_id="bad", url="javascript:alert(1)")
    source = FakeConnector(jobs=[bad, make_raw(external_id="good")])

    for attempt in range(1, 4):
        run = sync_source(db, source, deps(), FORCE)
        letter = db.scalars(select(IngestDeadLetter)).one()
        assert (run.failed, letter.attempts) == (1, attempt)
    assert letter.dead_at is not None and "http(s)" in letter.error

    run = sync_source(db, source, deps(), FORCE)
    assert (run.failed, run.skipped_dead, run.status) == (0, 1, "succeeded")


def test_changed_content_gets_a_fresh_chance(db: Session) -> None:
    source = FakeConnector(jobs=[make_raw(external_id="x", url="ftp://nope")])
    for _ in range(3):
        sync_source(db, source, deps(), FORCE)
    source.jobs = [make_raw(external_id="x", url="https://fixed.example/x")]

    run = sync_source(db, source, deps(), FORCE)

    assert (run.new, run.skipped_dead) == (1, 0)
    assert count(db, IngestDeadLetter) == 0  # a success clears the letter


def test_retry_lets_the_next_sync_try_again(db: Session) -> None:
    source = FakeConnector(jobs=[make_raw(external_id="x", url="ftp://nope")])
    for _ in range(3):
        sync_source(db, source, deps(), FORCE)
    letter = db.scalars(select(IngestDeadLetter)).one()

    assert deadletters.retry(db, [letter.id]) == 1
    db.flush()
    db.refresh(letter)
    assert (letter.dead_at, letter.attempts) == (None, 0)
    run = sync_source(db, source, deps(), FORCE)
    assert (run.failed, run.skipped_dead) == (1, 0)  # tried once more


def test_unusable_llm_answers_are_dead_lettered_so_tokens_stop_being_spent(db: Session) -> None:
    source = FakeConnector(jobs=[make_raw(external_id="j")])
    llm = FakeLLM(default="this is not JSON")

    for _ in range(3):
        sync_source(db, source, deps(llm=llm), FORCE)
    calls = len(llm.calls)
    letter = db.scalars(select(IngestDeadLetter)).one()
    assert (letter.task, letter.dead_at is not None) == ("extract", True)

    sync_source(db, source, deps(llm=llm), FORCE)
    assert len(llm.calls) == calls  # not asked again


def test_a_provider_outage_is_not_the_postings_fault(db: Session) -> None:
    source = FakeConnector(
        jobs=[make_raw(external_id=str(i), description_html=f"<p>Role {i}</p>") for i in range(4)]
    )
    llm = FakeLLM(script=[LLMUnavailableError("rate limited")] * 3, default=extraction_json())

    run = sync_source(db, source, deps(llm=llm), FORCE)

    assert run.failed == 3 and run.extracted == 0  # stopped after three outages in a row
    assert count(db, IngestDeadLetter) == 0
    run = sync_source(db, source, deps(llm=llm), FORCE)
    assert run.extracted == 4  # all extracted once the provider is back


def test_a_source_outage_expires_nothing_and_the_next_run_recovers(db: Session) -> None:
    source = FakeConnector(jobs=[make_raw(external_id=str(i)) for i in range(3)])
    sync_source(db, source, deps(), FORCE)
    source.error = "GET https://fake.example failed after 3 attempts: HTTP 503"

    failed = sync_source(db, source, deps(), FORCE)

    assert failed.status == "failed" and failed.expired == 0
    assert db.scalar(select(func.count()).where(Job.status == "active")) == 3
    source.error = None
    assert sync_source(db, source, deps(), FORCE).status == "succeeded"


class RateLimitedSource(Connector):
    """Fetches through the real get_json, from a mock server that answers 429."""

    name = "limited"
    base_url = "https://limited.example"
    terms_url = "https://limited.example/terms"
    attribution = "Limited"
    min_sync_interval = timedelta(hours=1)

    def __init__(self, retry_after: str) -> None:
        self.requests = 0
        self.retry_after = retry_after

    def fetch(self, client: httpx.Client) -> FetchResult:
        def handler(request: httpx.Request) -> httpx.Response:
            self.requests += 1
            return httpx.Response(429, headers={"Retry-After": self.retry_after})

        mock = httpx.Client(transport=httpx.MockTransport(handler))
        get_json(mock, self.base_url, sleep=lambda _: None)
        raise AssertionError("unreachable")


def test_a_rate_limited_source_is_left_alone_until_the_next_run(db: Session) -> None:
    source = RateLimitedSource(retry_after="3600")

    run = sync_source(db, source, deps(), FORCE)

    assert run.status == "failed" and "asked to wait 3600 s" in (run.error or "")
    assert source.requests == 1  # one request, then we stopped


def test_short_rate_limits_are_retried_a_bounded_number_of_times(db: Session) -> None:
    source = RateLimitedSource(retry_after="2")

    run = sync_source(db, source, deps(), FORCE)

    assert run.status == "failed" and "after 3 attempts" in (run.error or "")
    assert source.requests == 3


# --- The worker loop and the dead-letter command ---------------------------------------------


def test_the_worker_syncs_cleans_up_and_stops_on_request(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    stop_after_first: dict[str, threading.Event] = {}

    def fake_sync(*args: Any, should_stop: threading.Event | None = None, **kwargs: Any) -> int:
        calls.append("sync")
        assert should_stop is not None
        stop_after_first["event"] = should_stop
        should_stop.set()  # as if SIGTERM arrived during the run
        return 0

    monkeypatch.setattr(cli, "run_sync", fake_sync)
    monkeypatch.setattr(cli, "write_heartbeat", lambda deadline: calls.append("heartbeat"))
    monkeypatch.setattr(signal, "signal", lambda *args: None)
    monkeypatch.setattr(cli, "seconds_until_past_minute_zero", lambda now: 0.0)
    args = argparse.Namespace(every=3600, no_llm=True, max_extractions=10, cleanup=True)

    assert cli.schedule_loop(args) == 0
    # Stopped before the cleanup and without sleeping an hour.
    assert calls == ["heartbeat", "sync", "heartbeat"]


def test_the_worker_survives_a_failed_run(monkeypatch: pytest.MonkeyPatch) -> None:
    runs: list[int] = []
    stop = threading.Event()

    def failing_sync(*args: Any, should_stop: threading.Event | None = None, **kw: Any) -> int:
        runs.append(1)
        if len(runs) == 2:
            assert should_stop is not None
            should_stop.set()
            return 0
        raise ConnectionError("database restarting")

    monkeypatch.setattr(cli, "run_sync", failing_sync)
    monkeypatch.setattr(cli, "write_heartbeat", lambda deadline: None)
    monkeypatch.setattr(signal, "signal", lambda *args: None)
    monkeypatch.setattr(cli, "seconds_until_past_minute_zero", lambda now: 0.0)
    args = argparse.Namespace(every=0, no_llm=True, max_extractions=10, cleanup=False)

    assert cli.schedule_loop(args) == 0
    assert len(runs) == 2 and not stop.is_set()


@pytest.mark.parametrize(
    ("seconds_into_hour", "wait"), [(0, 60), (59.5, 0.5), (60, 0), (1800, 0), (3599, 0)]
)
def test_the_worker_never_starts_a_sync_in_minute_zero(seconds_into_hour: float,
                                                       wait: float) -> None:  # fmt: skip
    # Jobicy asks for syncs away from minute 00 of the hour.
    now = 1_798_027_200 + seconds_into_hour  # 2026-12-23 12:00:00 UTC
    assert cli.seconds_until_past_minute_zero(now) == pytest.approx(wait)


def test_dead_letter_commands(db: Session, monkeypatch: pytest.MonkeyPatch,
                              capsys: pytest.CaptureFixture[str]) -> None:  # fmt: skip
    source = FakeConnector(jobs=[make_raw(external_id="x", url="ftp://nope")])
    for _ in range(3):
        sync_source(db, source, deps(), FORCE)
    monkeypatch.setattr(cli, "Session", lambda engine: _Keep(db))
    monkeypatch.setattr(cli, "get_engine", lambda: None)

    assert cli.main(["dead-letters", "list"]) == 0
    assert "fake\tstore\tx\tdead" in capsys.readouterr().out
    assert cli.main(["dead-letters", "retry", "--all"]) == 0
    assert "1 posting(s)" in capsys.readouterr().out


class _Keep:
    """Hands the test's session to `with Session(...)` without closing it."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def __enter__(self) -> Session:
        return self.session

    def __exit__(self, *args: object) -> None:
        return None
