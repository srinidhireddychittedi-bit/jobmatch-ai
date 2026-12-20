"""The whole workflow over HTTP: upload, review, save, retrieve, delete."""

import json
import logging
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from jobmatch_ai.api.app import create_app
from jobmatch_ai.api.deps import get_embedder, get_resume_llm
from jobmatch_ai.config import get_settings
from jobmatch_ai.db.models import ProfileEmbedding, User, UserProfile, UserSkill
from jobmatch_ai.db.session import get_session
from jobmatch_ai.ingest.skills import sync_vocabulary
from jobmatch_ai.profile.models import CandidateProfile
from jobmatch_ai.profile.store import profile_text
from tests.factories import make_user
from tests.fakes import FakeEmbedder, FakeLLM
from tests.resume_files import PERSONAL, RESUME_LINES, make_docx, make_pdf
from tests.test_resume_extraction import answer


@pytest.fixture
def llm() -> FakeLLM:
    return FakeLLM(default=answer())


@pytest.fixture
def embedder() -> FakeEmbedder:
    return FakeEmbedder()


@pytest.fixture
def client(db: Session, llm: FakeLLM, embedder: FakeEmbedder) -> TestClient:
    def use_test_session() -> Iterator[Session]:
        yield db

    sync_vocabulary(db)
    app = create_app()
    app.dependency_overrides[get_session] = use_test_session
    app.dependency_overrides[get_resume_llm] = lambda: llm
    app.dependency_overrides[get_embedder] = lambda: embedder
    return TestClient(app)


def upload(client: TestClient, data: bytes, **form: str) -> Any:
    return client.post("/me/resume", files={"file": ("cv", data)}, data=form)


def count(db: Session, table: Any) -> int:
    return db.scalar(select(func.count()).select_from(table)) or 0


@pytest.mark.parametrize("make", [make_pdf, make_docx])
def test_upload_review_save_retrieve_delete(
    client: TestClient, db: Session, embedder: FakeEmbedder, make: Any
) -> None:
    draft = upload(client, make(RESUME_LINES), use_ai="true")
    assert draft.status_code == 200
    assert draft.json()["method"] == "llm"
    assert draft.json()["unmatched_skills"] == ["Flurbnetics"]
    assert count(db, UserProfile) == 0  # a draft is not saved
    assert client.get("/me/profile").status_code == 404

    reviewed = draft.json()["profile"]
    reviewed |= {"salary_floor": 65000, "salary_currency": "EUR"}
    reviewed["skills"].append({"name": "PostgreSQL", "level": "advanced"})
    saved = client.put("/me/profile", json=reviewed)
    assert saved.status_code == 200, saved.text

    body = client.get("/me/profile").json()
    assert body == saved.json()
    assert CandidateProfile.model_validate(body["profile"]) == CandidateProfile.model_validate(
        reviewed
    )
    assert body["matched_skills"] == ["kubernetes", "postgresql", "python"]
    assert body["embedded"] is True
    assert embedder.calls == [["Backend Engineer\nSkills: python, kubernetes, Flurbnetics, "
                               "PostgreSQL"]]  # fmt: skip
    stored = json.dumps(db.scalars(select(UserProfile.resume_json)).one()).lower()
    assert not any(value in stored for value in PERSONAL)

    assert client.delete("/me/profile").status_code == 204
    assert client.get("/me/profile").status_code == 404
    assert [count(db, t) for t in (UserProfile, UserSkill, ProfileEmbedding)] == [0, 0, 0]


def test_the_text_goes_to_the_llm_only_when_asked(client: TestClient, llm: FakeLLM) -> None:
    body = upload(client, make_pdf(RESUME_LINES)).json()

    assert body["method"] == "rules"
    assert llm.calls == []
    assert {"python", "django", "docker"} <= {s["name"] for s in body["profile"]["skills"]}


def test_bad_files_get_422_and_oversized_requests_413(client: TestClient) -> None:
    response = upload(client, b"not a resume")
    assert response.status_code == 422
    assert response.json()["detail"] == "Please upload a PDF or DOCX file."

    assert upload(client, b"%PDF-" + b"0" * (6 * 1024 * 1024)).status_code == 413


@pytest.mark.parametrize(
    "wrong",
    [
        {"seniority": "wizard"},
        {"years_experience": -1},
        {"salary_floor": 50000},  # no currency
        {"salary_floor": 10**12, "salary_currency": "EUR"},
        {"locations": ["a\x00b"]},
        {"skills": [{"name": " "}]},
        {"experience": [{"title": "x", "start": "2021-13"}]},
        {"experience": [{"title": "x", "start": "2021", "end": "2020-05"}]},
        {"email": "mira@example.com"},  # no such field
    ],
)
def test_invalid_profiles_are_refused(
    client: TestClient, db: Session, wrong: dict[str, Any]
) -> None:
    assert client.put("/me/profile", json=wrong).status_code == 422
    assert count(db, UserProfile) == 0


def test_saving_again_replaces_skills_and_embeds_only_changes(
    client: TestClient, db: Session, embedder: FakeEmbedder
) -> None:
    profile = {"target_titles": ["Senior Data Engineer"], "skills": [{"name": "python"}]}
    client.put("/me/profile", json=profile)
    client.put("/me/profile", json=profile | {"locations": ["Berlin"]})
    assert len(embedder.calls) == 1  # a location isn't part of the embedded text

    body = client.put("/me/profile", json=profile | {"skills": [{"name": "SQL"}]}).json()
    assert body["matched_skills"] == ["sql"]
    assert len(embedder.calls) == 2
    assert count(db, ProfileEmbedding) == 1
    assert count(db, User) == 1


def test_two_names_of_one_skill_are_stored_once(client: TestClient, db: Session) -> None:
    skills = [{"name": "K8s", "level": "expert"}, {"name": "kubernetes", "years": 3}]
    client.put("/me/profile", json={"skills": skills})

    row = db.scalars(select(UserSkill)).one()
    assert row.level == "expert" and row.years == 3


def test_a_failed_embedding_keeps_the_profile_but_no_old_vector(
    client: TestClient, db: Session, embedder: FakeEmbedder, monkeypatch: pytest.MonkeyPatch
) -> None:
    client.put("/me/profile", json={"target_titles": ["Data Engineer"]})

    def fail(texts: Any) -> Any:
        raise RuntimeError("no model")

    monkeypatch.setattr(embedder, "embed_documents", fail)
    body = client.put("/me/profile", json={"target_titles": ["Nurse"]}).json()

    assert body["profile"]["target_titles"] == ["Nurse"]
    assert body["embedded"] is False
    assert count(db, ProfileEmbedding) == 0


def test_another_users_profile_is_untouched(client: TestClient, db: Session) -> None:
    other = make_user(db)
    db.add(UserProfile(user_id=other.id, resume_json={"target_titles": ["Other"]}))
    db.flush()

    assert client.get("/me/profile").status_code == 404
    client.delete("/me/profile")
    assert count(db, UserProfile) == 1


def test_no_resume_text_in_any_log(
    client: TestClient, capsys: pytest.CaptureFixture[str], caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    body = upload(client, make_pdf(RESUME_LINES), use_ai="true").json()
    client.put("/me/profile", json=body["profile"])
    client.put("/me/profile", json={"seniority": "Beispiel Software GmbH"})

    captured = capsys.readouterr()
    records = " ".join(str(record.__dict__) for record in caplog.records)
    logged = (captured.out + captured.err + records).lower()
    assert "/me/resume" in logged
    for value in [*PERSONAL, "beispiel", "flurbnetics", "invented university"]:
        assert value not in logged


def test_profile_endpoints_do_not_exist_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JOBMATCH_ENVIRONMENT", "production")
    get_settings.cache_clear()
    try:
        assert TestClient(create_app()).get("/me/profile").status_code == 404
        assert "/me/profile" not in create_app().openapi()["paths"]
    finally:
        get_settings.cache_clear()


def test_profile_text_leaves_out_level_and_person() -> None:
    profile = CandidateProfile.model_validate(
        {
            "experience": [
                {"title": "Barista", "company": "Cafe", "start": "2015", "end": "2016"},
                {"title": "Senior Data Engineer", "company": "Beispiel", "current": True},
            ],
            "skills": [{"name": "python"}],
            "locations": ["Berlin"],
        }
    )

    assert profile_text(profile) == "Data Engineer\nSkills: python"
    assert profile_text(CandidateProfile()) == ""
