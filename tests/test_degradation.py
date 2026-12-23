"""Graceful degradation (Phase 8A): what still works when a dependency is gone.

- LLM off or failing: search, recommendations, summaries and saved jobs work (here).
- LLM off: the assistant says it can't answer, with a useful message
  (test_agent.py::test_without_an_llm_the_reply_says_so).
- LLM fails mid-turn: a confirmed save stays saved and is reported
  (test_agent.py::test_a_saved_job_stays_saved_and_is_reported_when_the_answer_fails).
- A job source fails: the API serves the jobs it has and the other sources still sync
  (here, test_ingest_reliability.py).
- The database is down: /ready answers 503, /health 200, other routes 503 with a code
  (here, test_ready.py).

All dependencies are fakes; nothing here calls a real LLM or source.
"""

from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from jobmatch_ai.api.deps import get_resume_llm, get_search_services
from jobmatch_ai.db.models import IngestRun
from jobmatch_ai.db.session import get_session
from jobmatch_ai.ingest.skills import sync_vocabulary
from jobmatch_ai.ingest.sync import SyncDeps, SyncOptions, sync_all
from jobmatch_ai.llm.base import LLMUnavailableError
from jobmatch_ai.profile.store import save_profile
from jobmatch_ai.search.service import SearchServices
from tests.factories import make_raw, make_source, make_test_app, sign_up
from tests.fakes import FakeConnector, FakeEmbedder, FakeLLM, unit_vector
from tests.test_recommendations import PROFILE
from tests.test_search import add_job

DOWN = LLMUnavailableError("provider down")


def world(db: Session, llm: Any) -> tuple[TestClient, int, list[int]]:
    """A signed-in user with a profile, three jobs, and the given LLM everywhere."""
    sync_vocabulary(db)
    embedder = FakeEmbedder(pinned={"Backend": unit_vector(384, 0)})
    app = make_test_app(db, embedder)
    app.dependency_overrides[get_search_services] = lambda: SearchServices(embedder, llm, None)
    app.dependency_overrides[get_resume_llm] = lambda: llm
    client = TestClient(app)
    user_id = sign_up(client)
    save_profile(db, user_id, PROFILE, embedder)
    source = make_source(db)
    jobs = [add_job(db, source, embedder, title=title, description="Python services, remote.")
            for title in ("Backend Engineer", "Backend Developer", "Pastry Chef")]  # fmt: skip
    return client, user_id, [job.id for job in jobs]


def test_search_works_without_an_llm(db: Session) -> None:
    client, _, jobs = world(db, None)

    response = client.post("/search", json={"query": "backend engineer"})

    assert response.status_code == 200
    assert response.json()["results"][0]["id"] in jobs[:2]


def test_search_works_when_the_llm_fails(db: Session) -> None:
    llm = FakeLLM(script=[DOWN] * 5)
    client, _, jobs = world(db, llm)

    response = client.post("/search", json={"query": "backend engineer"})

    assert response.status_code == 200
    assert response.json()["results"][0]["id"] in jobs[:2]
    assert llm.calls  # the LLM was asked, failed, and the rules answered instead


def test_recommendations_and_summaries_work_without_a_working_llm(db: Session) -> None:
    client, _, jobs = world(db, FakeLLM(script=[DOWN] * 5))

    response = client.get("/me/recommendations")
    assert response.status_code == 200
    ranked = [item["id"] for item in response.json()["results"]]
    assert ranked[0] in jobs[:2]

    summary = client.get(f"/me/recommendations/{ranked[0]}/summary", params={"use_ai": True})
    assert summary.status_code == 200
    assert summary.json()["method"] == "template"  # the rules wrote it

    assert (
        client.post("/me/interactions", json={"job_id": ranked[0], "type": "save"}).status_code
        == 201
    )
    assert [job["id"] for job in client.get("/me/saved").json()] == [ranked[0]]


def test_a_failing_source_does_not_affect_the_app_or_the_other_sources(db: Session) -> None:
    broken = FakeConnector("broken")
    broken.error = "GET https://broken.example failed after 3 attempts: HTTP 503"
    working = FakeConnector("working", jobs=[make_raw(title="Backend Engineer")])
    deps = SyncDeps(http=None, llm=None, embedder=FakeEmbedder())  # type: ignore[arg-type]

    report = sync_all(db, [broken, working], deps, SyncOptions(force=True))

    assert [run.status for run in report.runs] == ["failed", "succeeded"]
    assert db.query(IngestRun).filter_by(status="failed").count() == 1
    client = TestClient(make_test_app(db))
    response = client.post("/search", json={"query": "backend engineer"})
    assert response.status_code == 200 and response.json()["results"]


class DownSession:
    """A session whose database is unreachable."""

    def execute(self, *args: Any, **kwargs: Any) -> Any:
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    def scalar(self, *args: Any, **kwargs: Any) -> Any:
        return self.execute()

    def get(self, *args: Any, **kwargs: Any) -> Any:
        return self.execute()

    def commit(self) -> None:
        pass

    def rollback(self) -> None:
        pass

    def close(self) -> None:
        pass


def test_a_database_outage_is_a_503_with_a_code_not_a_500(db: Session) -> None:
    app = make_test_app(db)
    app.dependency_overrides[get_session] = lambda: DownSession()
    client = TestClient(app, raise_server_exceptions=False)

    health = client.get("/health")
    ready = client.get("/ready")
    job = client.get("/jobs/1")
    search = client.post("/search", json={"query": "python"})

    assert health.status_code == 200  # the process is fine: don't restart it
    assert ready.status_code == 503 and ready.json()["database"] == "down"
    for response in (job, search):
        assert response.status_code == 503
        assert response.json()["code"] == "database_unavailable"
        assert response.headers["retry-after"] == "5"
        assert "connection refused" not in response.text  # no internals
