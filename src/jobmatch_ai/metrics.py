"""Operational metrics: API requests and LLM calls, counted in memory and added to Postgres.

Each process (every uvicorn worker, the ingestion worker) counts in memory, per minute. A
background thread adds the counts to `request_metrics` and `llm_usage` once a minute with
an upsert (`count = count + new`), so the totals add up over all processes and survive
restarts. The admin dashboard (api/admin.py) reads them with plain SQL.

Why not Prometheus? It would be one more service to run and keep, and the dashboard that
already exists can read Postgres. The cost: at most one minute of counts is lost if a process
is killed, and while the database is down the counts wait in memory (up to MAX_PENDING_KEYS).

Only route templates ("/jobs/{job_id}"), methods, status classes, purposes and model names are
stored: no path with an id in it, no query, no user.
"""

import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

# Upper bounds in milliseconds; one more bucket counts everything slower.
LATENCY_BUCKETS_MS = (25, 50, 100, 250, 500, 1000, 2500, 5000, 10000)
# While the database is unreachable, keep at most this many (minute, route, ...) rows.
MAX_PENDING_KEYS = 20_000


def minute_of(moment: datetime) -> datetime:
    return moment.astimezone(UTC).replace(second=0, microsecond=0)


@dataclass
class RequestCounts:
    count: int = 0
    latency_ms_sum: float = 0.0
    buckets: list[int] = field(default_factory=lambda: [0] * (len(LATENCY_BUCKETS_MS) + 1))

    def add(self, other: "RequestCounts") -> None:
        self.count += other.count
        self.latency_ms_sum += other.latency_ms_sum
        self.buckets = [a + b for a, b in zip(self.buckets, other.buckets, strict=True)]


@dataclass
class LlmCounts:
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms_sum: float = 0.0
    cost_usd: Decimal = Decimal(0)

    def add(self, other: "LlmCounts") -> None:
        self.calls += other.calls
        self.input_tokens += other.input_tokens
        self.output_tokens += other.output_tokens
        self.latency_ms_sum += other.latency_ms_sum
        self.cost_usd += other.cost_usd


RequestKey = tuple[datetime, str, str, int]  # minute, route, method, status class
LlmKey = tuple[datetime, str, str, str]  # minute, purpose, model, outcome

UPSERT_REQUESTS = text("""
INSERT INTO request_metrics (minute, route, method, status_class, count, latency_ms_sum, buckets)
VALUES (:minute, :route, :method, :status_class, :count, :latency_ms_sum,
        CAST(:buckets AS integer[]))
ON CONFLICT (minute, route, method, status_class) DO UPDATE SET
  count = request_metrics.count + excluded.count,
  latency_ms_sum = request_metrics.latency_ms_sum + excluded.latency_ms_sum,
  buckets = ARRAY(SELECT a + b FROM unnest(request_metrics.buckets, excluded.buckets)
                  WITH ORDINALITY AS t(a, b, i) ORDER BY i)
""")
UPSERT_LLM = text("""
INSERT INTO llm_usage (minute, purpose, model, outcome, calls, input_tokens, output_tokens,
                       latency_ms_sum, cost_usd)
VALUES (:minute, :purpose, :model, :outcome, :calls, :input_tokens, :output_tokens,
        :latency_ms_sum, :cost_usd)
ON CONFLICT (minute, purpose, model, outcome) DO UPDATE SET
  calls = llm_usage.calls + excluded.calls,
  input_tokens = llm_usage.input_tokens + excluded.input_tokens,
  output_tokens = llm_usage.output_tokens + excluded.output_tokens,
  latency_ms_sum = llm_usage.latency_ms_sum + excluded.latency_ms_sum,
  cost_usd = llm_usage.cost_usd + excluded.cost_usd
""")


class Recorder:
    """Thread-safe counters of one process."""

    def __init__(self, now: Callable[[], datetime] = lambda: datetime.now(UTC)) -> None:
        self._lock = threading.Lock()
        self._now = now
        self.requests: dict[RequestKey, RequestCounts] = {}
        self.llm: dict[LlmKey, LlmCounts] = {}
        self.dropped = 0

    def request(self, route: str, method: str, status: int, latency_ms: float) -> None:
        one = RequestCounts(count=1, latency_ms_sum=latency_ms)
        bucket = next(
            (i for i, bound in enumerate(LATENCY_BUCKETS_MS) if latency_ms <= bound),
            len(LATENCY_BUCKETS_MS),
        )
        one.buckets[bucket] = 1
        key = (minute_of(self._now()), route, method, status // 100)
        with self._lock:
            self.requests.setdefault(key, RequestCounts()).add(one)

    def llm_call(
        self, purpose: str, model: str, ok: bool, input_tokens: int, output_tokens: int,
        latency_ms: float, cost_usd: float,
    ) -> None:  # fmt: skip
        one = LlmCounts(1, input_tokens, output_tokens, latency_ms, Decimal(str(cost_usd)))
        key = (minute_of(self._now()), purpose, model, "ok" if ok else "error")
        with self._lock:
            self.llm.setdefault(key, LlmCounts()).add(one)

    def take(self) -> tuple[dict[RequestKey, RequestCounts], dict[LlmKey, LlmCounts]]:
        with self._lock:
            taken = (self.requests, self.llm)
            self.requests, self.llm = {}, {}
        return taken

    def give_back(
        self, requests: dict[RequestKey, RequestCounts], llm: dict[LlmKey, LlmCounts]
    ) -> None:
        """After a failed write: keep the counts for the next try, within MAX_PENDING_KEYS."""
        with self._lock:
            for key, counts in requests.items():
                self.requests.setdefault(key, RequestCounts()).add(counts)
            for llm_key, llm_counts in llm.items():
                self.llm.setdefault(llm_key, LlmCounts()).add(llm_counts)
            while len(self.requests) > MAX_PENDING_KEYS:
                del self.requests[min(self.requests)]  # the oldest minute goes first
                self.dropped += 1

    def flush(self, session: Session) -> int:
        """Add the counts to the database. Returns the rows written. On a database error the
        counts are kept for the next flush and the error is raised."""
        requests, llm = self.take()
        if not requests and not llm:
            return 0
        try:
            if requests:
                session.execute(UPSERT_REQUESTS, [
                    {"minute": m, "route": r, "method": me, "status_class": s,
                     "count": c.count, "latency_ms_sum": c.latency_ms_sum, "buckets": c.buckets}
                    for (m, r, me, s), c in sorted(requests.items())
                ])  # fmt: skip
            if llm:
                session.execute(UPSERT_LLM, [
                    {"minute": m, "purpose": p, "model": mo, "outcome": o, "calls": c.calls,
                     "input_tokens": c.input_tokens, "output_tokens": c.output_tokens,
                     "latency_ms_sum": c.latency_ms_sum, "cost_usd": c.cost_usd}
                    for (m, p, mo, o), c in sorted(llm.items())
                ])  # fmt: skip
            session.commit()
        except Exception:
            session.rollback()
            self.give_back(requests, llm)
            raise
        return len(requests) + len(llm)


RECORDER = Recorder()


def flush_all(recorder: Recorder = RECORDER) -> bool:
    """Write this process's counts now. False (and a warning) if the database refused."""
    from jobmatch_ai.db.session import get_engine

    try:
        with Session(get_engine()) as session:
            recorder.flush(session)
    except SQLAlchemyError:
        logger.warning("metrics not written; kept for the next try", exc_info=True)
        return False
    return True


class Flusher:
    """Calls flush_all every `seconds` in a daemon thread, and once more on stop()."""

    def __init__(self, seconds: float, flush: Callable[[], bool] = flush_all) -> None:
        self.seconds = seconds
        self._flush = flush
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="metrics-flusher", daemon=True)

    def _run(self) -> None:
        while not self._stop.wait(self.seconds):
            self._flush()

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=self.seconds + 5)
        self._flush()  # what was counted since the last flush
