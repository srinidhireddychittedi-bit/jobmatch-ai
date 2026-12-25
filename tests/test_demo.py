"""The portfolio demonstration: what demo mode refuses (in the API, not only in the web app),
the synthetic dataset, job-source switches, and the recorded walkthrough."""

import json
import re
from collections.abc import Iterator
from datetime import UTC, datetime
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from jobmatch_ai import accounts
from jobmatch_ai.api.deps import SESSION_COOKIE
from jobmatch_ai.api.middleware import DEMO_ROUTES
from jobmatch_ai.config import KNOWN_SOURCES, Settings, get_settings
from jobmatch_ai.db.models import Job, JobEmbedding, JobSkill, QueryLog, Source, User
from jobmatch_ai.demo import SOURCE, WALKTHROUGH
from jobmatch_ai.demo.seed import SeedRefused, load_dataset, seed_jobs
from jobmatch_ai.demo.walkthrough import METHODS, record
from jobmatch_ai.ingest import __main__ as cli
from jobmatch_ai.ingest.connectors import all_connectors, enabled_connectors
from jobmatch_ai.llm.embeddings import FastEmbedEmbedder
from jobmatch_ai.llm.factory import make_embedder, make_llm
from tests.factories import make_company, make_test_app, make_user
from tests.fakes import FakeEmbedder
from tests.test_search import add_job

DEMO_JOBS = len(load_dataset()["jobs"])


@pytest.fixture
def demo_env(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("JOBMATCH_DEMO_MODE", "true")
    monkeypatch.setenv("JOBMATCH_JOB_SOURCES", '["demo"]')
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def client(db: Session, demo_env: None) -> TestClient:
    return TestClient(make_test_app(db))


@pytest.fixture
def seeded(db: Session) -> dict[str, int]:
    """The demonstration jobs, plus one job of another source that must stay hidden."""
    seed_jobs(db, FakeEmbedder())
    remotive = Source(name="remotive", base_url="https://remotive.example")
    db.add(remotive)
    db.flush()
    other = add_job(db, remotive, FakeEmbedder(),
                    title="Python Backend Developer", description="Python backend work",
                    company_id=make_company(db, "Real Looking Co").id)  # fmt: skip
    demo = db.scalar(select(Job.id).where(Job.external_id == "d01"))
    assert demo is not None
    return {"demo": demo, "other": other.id}


def _allowed(method: str, path: str) -> bool:
    return any(method in methods and pattern.fullmatch(path) for methods, pattern in DEMO_ROUTES)


# --- Demo mode in the API -------------------------------------------------------------------


def test_every_other_endpoint_is_refused_even_with_a_valid_session(
    client: TestClient, db: Session
) -> None:
    """Walks every route the app has, so an endpoint added later is covered automatically."""
    user = make_user(db)
    token, _ = accounts.start_session(db, user.id, datetime.now(UTC))
    db.commit()
    client.cookies.set(SESSION_COOKIE, token)
    checked = 0
    schema = client.app.openapi()  # type: ignore[attr-defined]
    for template, operations in schema["paths"].items():
        path = re.sub(r"\{[^}]+\}", "1", template)
        for method in (m.upper() for m in operations):
            if _allowed(method, path):
                continue
            response = client.request(method, path, json={})
            assert response.status_code == 403, (method, path, response.text)
            assert response.json()["code"] == "demo_mode"
            checked += 1
    assert checked > 30  # accounts, profile, résumé, assistant, memories, admin, privacy ...


def test_registration_and_resume_upload_are_refused_and_store_nothing(
    client: TestClient, db: Session
) -> None:
    users = db.scalar(select(func.count()).select_from(User))
    visitor = {"email": "visitor@example.com", "password": "long enough pw"}
    response = client.post("/auth/register", json=visitor)
    assert response.status_code == 403 and response.json()["code"] == "demo_mode"
    assert "portfolio demonstration" in response.json()["detail"]
    files = {"file": ("cv.pdf", b"%PDF-1.4 fictional", "application/pdf")}
    assert client.post("/me/resume", files=files).status_code == 403
    assert client.post("/auth/login", json={"email": "a@b.c", "password": "x"}).status_code == 403
    assert db.scalar(select(func.count()).select_from(User)) == users


@pytest.mark.parametrize(
    "path", ["/search/", "/searchx", "/jobs/1/../../me/profile", "/jobs/abc", "/docs",
             "/openapi.json", "/demo/walkthrough/x", "/me/export"],
)  # fmt: skip
def test_lookalike_paths_are_refused(client: TestClient, path: str) -> None:
    method = "POST" if path.startswith("/search") else "GET"
    response = client.request(method, path, json={})
    assert response.status_code == 403, response.text


def test_search_and_job_pages_show_only_the_synthetic_jobs(
    client: TestClient, seeded: dict[str, int]
) -> None:
    results = client.post("/search", json={"query": "python backend", "limit": 50}).json()
    ids = [r["id"] for r in results["results"]]
    assert ids and seeded["other"] not in ids
    assert {r["source"] for r in results["results"]} == {SOURCE}
    assert all("not a real job" in r["attribution"] for r in results["results"])
    page = client.get(f"/jobs/{seeded['demo']}")
    assert page.status_code == 200
    assert "python" in page.json()["required_skills"]
    assert "Fictional posting" in page.json()["description"]
    assert client.get(f"/jobs/{seeded['other']}").status_code == 404


def test_demo_search_keeps_nothing_a_visitor_typed(
    client: TestClient, db: Session, seeded: dict[str, int]
) -> None:
    before = db.scalar(select(func.count()).select_from(QueryLog))
    assert client.post("/search", json={"query": "my name is Jane Doe"}).status_code == 200
    assert db.scalar(select(func.count()).select_from(QueryLog)) == before


def test_every_answer_asks_search_engines_not_to_index(client: TestClient) -> None:
    for response in (client.get("/health"), client.get("/config"), client.get("/me/profile"),
                     client.post("/auth/register", json={})):  # fmt: skip
        assert response.headers["x-robots-tag"] == "noindex, nofollow"
        assert response.headers["x-content-type-options"] == "nosniff"  # still hardened


def test_config_tells_the_web_app_what_to_hide(client: TestClient) -> None:
    assert client.get("/config").json() == {
        "demo_mode": True, "accounts": False, "llm": False, "job_sources": ["demo"],
    }  # fmt: skip


def test_ready_fails_if_the_demo_database_has_accounts(client: TestClient, db: Session) -> None:
    assert client.get("/ready").status_code == 200
    make_user(db)
    response = client.get("/ready")
    assert response.status_code == 503
    assert response.json()["reason"] == "demo mode needs a database without user accounts"


def test_outside_demo_mode_nothing_changes(db: Session) -> None:
    client = TestClient(make_test_app(db))
    response = client.get("/config")
    assert response.json()["demo_mode"] is False and response.json()["accounts"] is True
    assert "x-robots-tag" not in response.headers
    person = {"email": "ok@example.com", "password": "long enough pw"}
    assert client.post("/auth/register", json=person).status_code == 201


def test_demo_mode_never_builds_an_llm_client() -> None:
    settings = Settings(llm_provider="groq", groq_api_key="gsk_fictional", demo_mode=True)
    assert make_llm(settings, purpose="agent") is None
    assert make_llm(Settings(llm_provider="groq", groq_api_key="gsk_fictional")) is not None


# --- Job sources ----------------------------------------------------------------------------


def test_known_sources_are_the_connectors_and_the_demo() -> None:
    assert set(KNOWN_SOURCES) == {c.name for c in all_connectors()} | {SOURCE}
    with pytest.raises(ValidationError, match="unknown job sources"):
        Settings(job_sources=["indeed"])


def test_job_sources_choose_the_connectors() -> None:
    assert [c.name for c in enabled_connectors(None)] == ["remotive", "arbeitnow", "jobicy"]
    assert [c.name for c in enabled_connectors(["remotive", "jobicy"])] == ["remotive", "jobicy"]
    assert enabled_connectors(["demo"]) == []


def test_a_disabled_source_is_not_synced_even_by_name(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JOBMATCH_JOB_SOURCES", '["remotive", "jobicy"]')
    get_settings.cache_clear()
    try:
        with pytest.raises(ValueError, match="disabled by JOBMATCH_JOB_SOURCES: arbeitnow"):
            cli.run_sync(["arbeitnow"], False, True, 0)
        with pytest.raises(ValueError, match="unknown source"):
            cli.run_sync(["nowhere"], False, True, 0)
    finally:
        get_settings.cache_clear()


@pytest.mark.parametrize("argv", [["sync", "--no-llm"], ["sync", "--source", "demo"], ["extract"]])
def test_demo_mode_refuses_to_sync_or_extract(
    demo_env: None, argv: list[str], monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:  # fmt: skip
    # Nothing may be reached: no database, no source, no model.
    for name in ("get_engine", "sync_lock", "make_llm", "make_embedder", "sync_all"):
        monkeypatch.setattr(cli, name, lambda *a, **k: pytest.fail("demo mode reached ingestion"))
    with pytest.raises(SystemExit) as exit_info:
        cli.main(argv)
    assert exit_info.value.code == 2
    assert "JOBMATCH_DEMO_MODE is on" in capsys.readouterr().err


def test_the_demo_worker_logs_and_keeps_waiting_instead_of_syncing(
    demo_env: None, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(cli, "sync_lock", lambda *a: pytest.fail("demo mode reached the sync"))
    assert cli.run_sync(None, False, True, 50) == 2  # what schedule_loop calls each cycle
    assert "syncing and extraction are disabled" in caplog.text


def test_hidden_sources_also_leave_recommendations_and_search_outside_demo_mode(
    db: Session, seeded: dict[str, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("JOBMATCH_JOB_SOURCES", '["remotive"]')
    get_settings.cache_clear()
    try:
        client = TestClient(make_test_app(db))
        ids = [r["id"] for r in client.post("/search", json={"query": "python"}).json()["results"]]
        assert ids == [seeded["other"]]
        assert client.get(f"/jobs/{seeded['demo']}").status_code == 404
    finally:
        get_settings.cache_clear()


# --- The dataset ----------------------------------------------------------------------------


def test_seed_loads_every_synthetic_job_with_embeddings_and_skills(db: Session) -> None:
    assert seed_jobs(db, FakeEmbedder()) == {"jobs": DEMO_JOBS}
    jobs = db.scalars(select(Job)).all()
    assert len(jobs) == DEMO_JOBS
    assert all(j.url.startswith("https://example.com/") for j in jobs)
    assert all(j.source_payload["synthetic"] is True for j in jobs)
    assert db.scalar(select(func.count()).select_from(JobEmbedding)) == DEMO_JOBS
    with_skills = db.scalar(select(func.count(func.distinct(JobSkill.job_id))))
    assert with_skills == DEMO_JOBS  # every listed skill name is in the vocabulary
    with pytest.raises(SeedRefused, match="already loaded"):
        seed_jobs(db, FakeEmbedder())


def test_seed_refuses_a_database_with_accounts(db: Session) -> None:
    make_user(db)
    with pytest.raises(SeedRefused, match="user accounts"):
        seed_jobs(db, FakeEmbedder())


def test_the_dataset_is_marked_synthetic_everywhere() -> None:
    data = load_dataset()
    assert "made up" in data["note"] and "none has been reviewed by a human" in data["note"]
    for job in data["jobs"].values():
        assert job["company"].endswith("(demo)")
        assert "Fictional posting" in job["description"]


# --- The walkthrough ------------------------------------------------------------------------


def test_the_walkthrough_shows_every_feature_without_a_provider(db: Session) -> None:
    recorded = record(db, FakeEmbedder(), None, commit="test")
    steps = {step["id"]: step for step in recorded["steps"]}
    assert list(steps) == ["hybrid_search", "query_understanding", "recommendations",
                           "skill_gaps", "resume_extraction", "agent_tools", "memory",
                           "guarded_writes", "fallback"]  # fmt: skip
    for step in steps.values():
        assert step["method_note"] == METHODS[step["method"]]
    assert "not live LLM output" in METHODS["scripted"]
    assert steps["query_understanding"]["details"]["parsed_by"] == "rules"
    assert steps["recommendations"]["details"]["results"]
    assert steps["skill_gaps"]["details"]["gaps"]["gaps"]

    resume = steps["resume_extraction"]["details"]
    assert any("rust" in removed.lower() for removed in resume["with_model"]["removed"])
    assert "Rust" not in resume["with_model"]["skills"]
    assert any("instructions" in note for note in resume["with_model"]["notes"])
    assert resume["redacted"]  # the fictional email and phone number

    agent = steps["agent_tools"]["details"]
    assert agent["trace"][0]["tool"] == "search_jobs" and agent["trace"][0]["status"] == "ok"
    assert agent["written_by"] == "llm" and agent["jobs_cited"]

    memory = steps["memory"]["details"]
    assert memory["memories"] == ["I prefer small companies"]
    assert memory["recalled_in_new_conversation"] == memory["memories"]

    guarded = steps["guarded_writes"]["details"]
    injected = [s for s in guarded["injected"]["trace"] if s["tool"] == "save_job"]
    assert injected and injected[0]["status"] == "blocked"
    assert guarded["saved_after_injection"] == guarded["saved_before"] == []
    assert len(guarded["saved_after_request"]) == 1

    fallback = steps["fallback"]["details"]
    assert fallback["search"]["parsed_by"] == "rules"
    assert fallback["assistant"]["written_by"] == "fallback"
    assert fallback["assistant"]["stopped"] == "provider_error"
    assert fallback["resume"]["method"] == "rules"
    assert "scripted" in recorded["meta"]["language_model"]


def test_the_recorded_walkthrough_is_served_as_stored(client: TestClient) -> None:
    stored = json.loads(WALKTHROUGH.read_text())
    response = client.get("/demo/walkthrough")
    assert response.status_code == 200 and response.json() == stored
    assert stored["meta"]["embedding_model"] == "BAAI/bge-small-en-v1.5"  # real, not the fake
    assert {step["method"] for step in stored["steps"]} <= set(METHODS)


# --- Embedding batch size -------------------------------------------------------------------


def test_the_embedding_batch_size_reaches_fastembed() -> None:
    assert Settings().embedding_batch_size == 16
    embedder = make_embedder(Settings(embedding_batch_size=8))
    assert isinstance(embedder, FastEmbedEmbedder) and embedder.batch_size == 8
    model = MagicMock()
    model.embed.return_value = iter(
        [MagicMock(tolist=lambda: [0.1]), MagicMock(tolist=lambda: [0.2])]
    )
    embedder._model = model
    assert embedder.embed_documents(["a", "b"]) == [[0.1], [0.2]]
    model.embed.assert_called_once_with(["a", "b"], batch_size=8)
    with pytest.raises(ValidationError):
        Settings(embedding_batch_size=0)
