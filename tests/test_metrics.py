"""Operational metrics (Phase 8A): counting, writing to Postgres from several processes, LLM
metering, and the admin dashboard's definitions. All numbers here come from synthetic rows."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from jobmatch_ai.api.admin import _p95
from jobmatch_ai.db.models import (
    Interaction,
    LlmUsage,
    RecommendationImpression,
    RequestMetric,
    User,
)
from jobmatch_ai.llm.base import LLMUnavailableError
from jobmatch_ai.llm.metered import MeteredClient
from jobmatch_ai.metrics import LATENCY_BUCKETS_MS, RECORDER, Flusher, Recorder
from tests.factories import make_job, make_source, make_test_app, make_user, sign_up
from tests.fakes import FakeChat

MINUTE = datetime(2026, 12, 23, 10, 15, tzinfo=UTC)


def recorder() -> Recorder:
    return Recorder(now=lambda: MINUTE + timedelta(seconds=30))


def test_requests_are_counted_per_minute_route_and_status_class() -> None:
    r = recorder()
    for status, ms in [(200, 12), (201, 80), (404, 3), (500, 20_000)]:
        r.request("/jobs/{job_id}", "GET", status, ms)

    ok = r.requests[(MINUTE, "/jobs/{job_id}", "GET", 2)]
    assert (ok.count, ok.latency_ms_sum) == (2, 92)
    assert ok.buckets[0] == 1 and ok.buckets[2] == 1  # <= 25 ms and <= 100 ms
    assert r.requests[(MINUTE, "/jobs/{job_id}", "GET", 5)].buckets[-1] == 1  # over 10 s


def test_two_processes_add_up_in_the_database(db: Session) -> None:
    first, second = recorder(), recorder()
    first.request("/search", "POST", 200, 40)
    second.request("/search", "POST", 200, 60)
    second.llm_call("agent", "m", True, 100, 20, 900.0, 0.001)

    assert first.flush(db) == 1
    assert second.flush(db) == 2

    row = db.get_one(RequestMetric, (MINUTE, "/search", "POST", 2))
    assert (row.count, row.latency_ms_sum, sum(row.buckets)) == (2, 100.0, 2)
    assert row.buckets[1] == 1 and row.buckets[2] == 1
    usage = db.get_one(LlmUsage, (MINUTE, "agent", "m", "ok"))
    assert (usage.calls, usage.input_tokens, usage.output_tokens) == (1, 100, 20)
    assert first.requests == {} and second.llm == {}  # nothing is written twice


def test_counts_survive_a_failed_write() -> None:
    r = recorder()
    r.request("/search", "POST", 200, 40)

    class Down:
        def execute(self, *args: Any) -> None:
            raise ConnectionError("database down")

        def rollback(self) -> None:
            pass

    with pytest.raises(ConnectionError):
        r.flush(Down())  # type: ignore[arg-type]
    assert r.requests[(MINUTE, "/search", "POST", 2)].count == 1


def test_the_flusher_writes_once_more_when_stopped() -> None:
    flushed: list[int] = []

    def flush() -> bool:
        flushed.append(1)
        return True

    flusher = Flusher(3600, flush=flush)
    flusher.start()
    flusher.stop()
    assert flushed == [1]


def test_the_api_records_route_templates_never_real_paths(db: Session) -> None:
    client = TestClient(make_test_app(db))
    RECORDER.take()
    source = make_source(db)
    job = make_job(db, source)

    client.get(f"/jobs/{job.id}")
    client.get("/no/such/page/with-secret-text")

    routes = {key[1] for key in RECORDER.take()[0]}
    assert "/jobs/{job_id}" in routes and "unmatched" in routes
    assert not any(str(job.id) in route or "secret" in route for route in routes)


def test_metered_client_counts_answers_and_failures() -> None:
    r = recorder()
    client = MeteredClient(FakeChat(default={"a": 1}), "extraction", r)
    client.complete([{"role": "user", "content": "hi"}])
    failing = MeteredClient(FakeChat(script=[LLMUnavailableError("down")]), "extraction", r)
    with pytest.raises(LLMUnavailableError):
        failing.complete([{"role": "user", "content": "hi"}])
    chat = MeteredClient(FakeChat(default="Hello."), "agent", r)
    chat.chat([{"role": "user", "content": "hi"}], [])

    ok = r.llm[(MINUTE, "extraction", "fake-model", "ok")]
    assert (ok.calls, ok.input_tokens, ok.output_tokens) == (1, 100, 20)
    assert r.llm[(MINUTE, "extraction", "fake-model", "error")].calls == 1
    assert r.llm[(MINUTE, "agent", "fake-model", "ok")].calls == 1
    assert client.model == "fake-model"


def test_p95_is_the_upper_bound_of_its_bucket() -> None:
    buckets = [0] * (len(LATENCY_BUCKETS_MS) + 1)
    assert _p95(buckets) is None
    buckets[0], buckets[3] = 94, 6  # 94 requests <= 25 ms, 6 <= 250 ms
    assert _p95(buckets) == 250.0
    buckets[3] = 5
    buckets[0] = 95
    assert _p95(buckets) == 25.0


def admin_client(db: Session) -> TestClient:
    client = TestClient(make_test_app(db))
    admin_id = sign_up(client)
    db.get_one(User, admin_id).is_admin = True
    db.flush()
    return client


def test_dashboard_definitions_and_denominators(db: Session) -> None:
    now = datetime.now(UTC).replace(second=0, microsecond=0)
    db.add_all([
        RequestMetric(minute=now, route="/search", method="POST", status_class=2, count=18,
                      latency_ms_sum=900.0, buckets=[10, 8, 0, 0, 0, 0, 0, 0, 0, 0]),
        RequestMetric(minute=now, route="/search", method="POST", status_class=5, count=2,
                      latency_ms_sum=100.0, buckets=[2, 0, 0, 0, 0, 0, 0, 0, 0, 0]),
        RequestMetric(minute=now, route="/health", method="GET", status_class=2, count=500,
                      latency_ms_sum=500.0, buckets=[500, 0, 0, 0, 0, 0, 0, 0, 0, 0]),
        RequestMetric(minute=now, route="/ready", method="GET", status_class=5, count=1,
                      latency_ms_sum=5.0, buckets=[1, 0, 0, 0, 0, 0, 0, 0, 0, 0]),
        RequestMetric(minute=now, route="/ready", method="GET", status_class=2, count=3,
                      latency_ms_sum=5.0, buckets=[3, 0, 0, 0, 0, 0, 0, 0, 0, 0]),
        RequestMetric(minute=now - timedelta(days=2), route="/search", method="POST",
                      status_class=5, count=99, latency_ms_sum=1.0,
                      buckets=[99, 0, 0, 0, 0, 0, 0, 0, 0, 0]),  # older than 24 hours
        LlmUsage(minute=now, purpose="agent", model="m", outcome="ok", calls=3,
                 input_tokens=300, output_tokens=60, latency_ms_sum=3000.0, cost_usd=0.0012),
        LlmUsage(minute=now, purpose="agent", model="m", outcome="error", calls=1,
                 input_tokens=0, output_tokens=0, latency_ms_sum=1000.0, cost_usd=0),
    ])  # fmt: skip
    client = admin_client(db)
    viewer = make_user(db).id
    source = make_source(db)
    jobs = [make_job(db, source) for _ in range(4)]
    shown = now - timedelta(days=1)
    for job in jobs:  # four pairs; job 0 shown twice
        db.add(
            RecommendationImpression(
                user_id=viewer,
                job_id=job.id,
                position=1,
                ranking="weighted",
                personalised=False,
                shown_at=shown,
            )
        )
    db.add(
        RecommendationImpression(
            user_id=viewer,
            job_id=jobs[0].id,
            position=2,
            ranking="weighted",
            personalised=False,
            shown_at=now,
        )
    )
    db.add_all([
        Interaction(user_id=viewer, job_id=jobs[0].id, type="view", created_at=now),
        Interaction(user_id=viewer, job_id=jobs[1].id, type="save", created_at=now),
        # Before the job was ever shown: not caused by the recommendation.
        Interaction(user_id=viewer, job_id=jobs[2].id, type="view",
                    created_at=shown - timedelta(days=3)),
    ])  # fmt: skip
    db.flush()

    metrics = {m["key"]: m for m in client.get("/admin/stats").json()["metrics"]}

    def pair(key: str) -> tuple[Any, Any]:
        return metrics[key]["value"], metrics[key]["denominator"]

    assert pair("api_server_errors_24h") == (2, 20)  # health checks and old rows left out
    assert metrics["api_requests_24h"]["value"] == 20  # in memory until flushed
    assert pair("db_ready_failures_24h") == (1, 4)
    assert pair("llm_errors_30d") == (1, 4)
    assert metrics["llm_tokens_30d"]["value"] == 360
    assert metrics["llm_mean_latency_ms_30d"]["value"] == 1000
    assert metrics["llm_cost_estimate_30d"]["value"] == pytest.approx(0.0012)
    assert pair("rec_pairs_30d") == (4, None)
    assert pair("rec_open_rate_30d") == (1, 4)
    assert pair("rec_save_rate_30d") == (1, 4)
    assert all(m["definition"] for m in metrics.values())


def test_an_empty_dashboard_reports_nothing_instead_of_inventing(db: Session) -> None:
    db.execute(text("DELETE FROM request_metrics"))
    db.execute(text("DELETE FROM llm_usage"))
    client = admin_client(db)
    RECORDER.take()

    body = client.get("/admin/stats").json()
    metrics = {m["key"]: m for m in body["metrics"]}

    assert metrics["llm_calls_30d"]["value"] == 0
    assert metrics["llm_mean_latency_ms_30d"]["value"] is None  # nothing to average
    assert metrics["api_p95_latency_ms_24h"]["value"] is None
    assert metrics["hours_since_sync"]["value"] is None  # never synced
    assert body["llm_by_purpose"] == []
    assert db.scalar(select(func.count()).select_from(RequestMetric)) == 0
