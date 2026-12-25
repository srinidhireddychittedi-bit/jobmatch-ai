"""Accounts, sessions, and that every private endpoint needs the right user."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from jobmatch_ai import accounts, ratelimit
from jobmatch_ai.api.app import create_app
from jobmatch_ai.api.deps import SESSION_COOKIE, get_embedder, get_search_services
from jobmatch_ai.config import Settings, get_settings
from jobmatch_ai.db.models import AgentMemory, AgentSession, AuthSession, Interaction, User
from jobmatch_ai.db.session import get_session
from jobmatch_ai.profile.models import CandidateProfile
from jobmatch_ai.profile.store import save_profile
from jobmatch_ai.search.service import SearchServices
from tests.factories import PASSWORD, make_source, make_user, sign_up
from tests.fakes import FakeEmbedder
from tests.test_search import add_job


@pytest.fixture
def embedder() -> FakeEmbedder:
    return FakeEmbedder()


@pytest.fixture
def app(db: Session, embedder: FakeEmbedder) -> Any:
    def use_test_session() -> Iterator[Session]:
        yield db

    app = create_app()
    app.dependency_overrides[get_session] = use_test_session
    app.dependency_overrides[get_embedder] = lambda: embedder
    app.dependency_overrides[get_search_services] = lambda: SearchServices(embedder, None, None)
    return app


@pytest.fixture
def client(app: Any) -> TestClient:
    return TestClient(app)


def login(client: TestClient, email: str, password: str = PASSWORD) -> Any:
    return client.post("/auth/login", json={"email": email, "password": password})


# --- Registration and sign-in ---------------------------------------------------------------


def test_register_signs_in_with_a_cookie_scripts_cannot_read(
    client: TestClient, db: Session
) -> None:
    response = client.post(
        "/auth/register", json={"email": "Ada@Example.com", "password": PASSWORD}
    )

    assert response.status_code == 201
    cookie = response.headers["set-cookie"].lower()
    assert f"{SESSION_COOKIE}=" in cookie
    assert "httponly" in cookie and "samesite=strict" in cookie and "path=/" in cookie
    assert "secure" not in cookie  # plain http locally; production adds it (tested below)
    assert "access_token" not in response.text  # the token never reaches page scripts
    email = client.get("/auth/me").json()["email"]
    assert email.lower() == "ada@example.com"
    stored = db.scalar(select(User.password_hash).where(User.email == email))
    assert stored is not None and stored.startswith("$argon2id$") and PASSWORD not in stored


@pytest.mark.parametrize(
    "body",
    [
        {"email": "not-an-email", "password": PASSWORD},
        {"email": "a@example.com", "password": "short"},
        {"email": "a@example.com", "password": "x" * 129},
        {"email": "a@example.com", "password": PASSWORD, "is_admin": True},
        {"email": "longpassword@example.com", "password": "LongPassword@example.com"},
    ],
)
def test_invalid_registrations_are_refused(client: TestClient, body: dict[str, Any]) -> None:
    assert client.post("/auth/register", json=body).status_code == 422


def test_an_email_has_one_account_whatever_its_case(client: TestClient) -> None:
    sign_up(client, "bob@example.com")
    response = client.post(
        "/auth/register", json={"email": "BOB@example.com", "password": PASSWORD}
    )

    assert response.status_code == 409


def test_login_and_logout(client: TestClient, app: Any, db: Session) -> None:
    sign_up(TestClient(app), "carol@example.com")

    assert login(client, "carol@example.com").status_code == 200
    token = client.cookies[SESSION_COOKIE]
    assert client.get("/auth/me").status_code == 200

    assert client.post("/auth/logout").status_code == 204
    assert client.get("/auth/me").status_code == 401
    # The old token is dead on the server too, not only removed from this browser.
    stolen = TestClient(app, cookies={SESSION_COOKIE: token})
    assert stolen.get("/auth/me").status_code == 401
    assert db.scalar(select(func.count()).select_from(AuthSession).where(
        AuthSession.revoked_at.is_not(None))) == 1  # fmt: skip


def test_wrong_password_and_unknown_email_look_the_same(client: TestClient, app: Any) -> None:
    sign_up(TestClient(app), "dan@example.com")

    wrong = login(client, "dan@example.com", "wrong password!")
    unknown = login(client, "nobody@example.com")

    assert wrong.status_code == unknown.status_code == 401
    assert (
        wrong.json()
        == unknown.json()
        == {"detail": "Incorrect email or password.", "code": "invalid_credentials"}
    )
    assert SESSION_COOKIE not in client.cookies


def test_a_user_without_a_password_cannot_sign_in(client: TestClient, db: Session) -> None:
    make_user(db, "imported@example.com")  # e.g. created by a script, password_hash NULL

    assert login(client, "imported@example.com").status_code == 401


def test_repeated_failures_pause_sign_in_for_that_email(client: TestClient, app: Any) -> None:
    sign_up(TestClient(app), "eve@example.com")
    sign_up(TestClient(app), "frank@example.com")
    for _ in range(ratelimit.limit_for("login_fail_account_ip").count):
        assert login(client, "eve@example.com", "guess guess").status_code == 401

    paused = login(client, "EVE@example.com")  # even the right password waits

    assert paused.status_code == 429
    assert paused.json()["code"] == "login_paused"
    assert 0 < int(paused.headers["retry-after"]) <= 15 * 60
    assert login(client, "frank@example.com").status_code == 200  # other accounts unaffected


def test_success_clears_earlier_failures(client: TestClient, app: Any) -> None:
    sign_up(TestClient(app), "gina@example.com")
    limit = ratelimit.limit_for("login_fail_account_ip").count
    for _ in range(limit - 1):
        login(client, "gina@example.com", "guess guess")
    assert login(client, "gina@example.com").status_code == 200

    for _ in range(limit - 1):  # a fresh allowance after the success
        assert login(client, "gina@example.com", "guess guess").status_code == 401
    assert login(client, "gina@example.com").status_code == 200


def from_address(app: Any, address: str) -> TestClient:
    return TestClient(app, client=(address, 50000))


def test_an_attacker_cannot_lock_the_owner_out_of_their_own_browser(app: Any) -> None:
    """Guessing from many addresses pauses the account everywhere except in browsers the owner
    has signed in with before (they hold a device cookie)."""
    owner = TestClient(app)
    sign_up(owner, "hana@example.com")
    owner.post("/auth/logout")
    attempts = ratelimit.limit_for("login_fail_account").count
    for i in range(attempts):
        attacker = from_address(app, f"203.0.113.{i % 250 + 1}")  # a new address every time
        assert login(attacker, "hana@example.com", "guess guess").status_code == 401

    elsewhere = login(from_address(app, "198.51.100.7"), "hana@example.com")
    assert elsewhere.status_code == 429
    assert login(owner, "hana@example.com").status_code == 200


def test_guessing_with_a_stolen_device_cookie_is_limited_too(app: Any) -> None:
    browser = TestClient(app)
    sign_up(browser, "ivan@example.com")
    browser.post("/auth/logout")
    for _ in range(ratelimit.limit_for("login_fail_device").count):
        assert login(browser, "ivan@example.com", "guess guess").status_code == 401

    assert login(browser, "ivan@example.com").status_code == 429


def test_a_device_cookie_of_another_account_does_not_help(app: Any) -> None:
    browser = TestClient(app)
    sign_up(browser, "jo@example.com")
    sign_up(TestClient(app), "kim@example.com")
    for i in range(ratelimit.limit_for("login_fail_account").count):
        login(from_address(app, f"203.0.113.{i + 1}"), "kim@example.com", "guess guess")

    assert login(browser, "kim@example.com").status_code == 429


def test_many_sign_ins_from_one_address_are_limited(app: Any) -> None:
    client = from_address(app, "192.0.2.10")
    for i in range(ratelimit.limit_for("login_ip").count):
        login(client, f"nobody{i}@example.com", "guess guess")

    refused = login(client, "someone@example.com")
    assert refused.status_code == 429
    assert refused.json()["code"] == "rate_limited"
    assert int(refused.headers["retry-after"]) > 0
    assert login(from_address(app, "192.0.2.11"), "someone@example.com").status_code == 401


def test_a_forwarded_address_is_ignored_unless_it_comes_from_a_trusted_proxy(app: Any) -> None:
    client = from_address(app, "192.0.2.20")
    for i in range(ratelimit.limit_for("login_ip").count):
        # A different made-up X-Forwarded-For each time must not give a new allowance.
        client.post("/auth/login", json={"email": "x@example.com", "password": "guess guess"},
                    headers={"X-Forwarded-For": f"10.0.0.{i + 1}"})  # fmt: skip
    assert login(client, "x@example.com").status_code == 429


def test_the_rightmost_untrusted_forwarded_address_counts(monkeypatch: Any) -> None:
    from starlette.requests import Request

    from jobmatch_ai.api.deps import client_ip

    monkeypatch.setenv("JOBMATCH_TRUSTED_PROXIES", '["10.0.0.1"]')
    get_settings.cache_clear()

    def request(peer: str, forwarded: str) -> Request:
        headers = [(b"x-forwarded-for", forwarded.encode())]
        return Request({"type": "http", "client": (peer, 1), "headers": headers})

    try:
        assert client_ip(request("10.0.0.1", "1.1.1.1, 192.0.2.5")) == "192.0.2.5"
        assert client_ip(request("10.0.0.1", "192.0.2.5, 10.0.0.1")) == "192.0.2.5"
        assert client_ip(request("192.0.2.9", "1.1.1.1")) == "192.0.2.9"  # not our proxy
    finally:
        get_settings.cache_clear()


# --- Tokens -------------------------------------------------------------------------------


def test_expired_and_forged_tokens_are_refused(app: Any, db: Session) -> None:
    user = make_user(db)
    past = datetime.now(UTC) - timedelta(hours=get_settings().session_hours + 1)
    expired, _ = accounts.start_session(db, user.id, past)
    valid, _ = accounts.start_session(db, user.id, datetime.now(UTC))
    claims = jwt.decode(valid, options={"verify_signature": False})
    other_secret = jwt.encode(claims, "x" * 32, algorithm="HS256")
    unsigned = jwt.encode(claims, None, algorithm="none")
    other_user = jwt.encode({**claims, "sub": str(user.id + 1)}, accounts._secret(), "HS256")
    db.flush()

    def status(token: str) -> int:
        return TestClient(app, cookies={SESSION_COOKIE: token}).get("/auth/me").status_code

    assert status(valid) == 200
    for token in (expired, other_secret, unsigned, other_user, "garbage", ""):
        assert status(token) == 401


# --- Every private endpoint needs sign-in ---------------------------------------------------


def test_every_private_endpoint_needs_sign_in(client: TestClient, app: Any) -> None:
    paths = {p: ops for p, ops in app.openapi()["paths"].items() if p.startswith("/me")}
    checked = 0
    for template, operations in paths.items():
        path = template.replace("{session_id}", "1").replace("{memory_id}", "1")
        path = path.replace("{job_id}", "1").replace("{feedback_id}", "1")
        for method in operations:
            response = client.request(method.upper(), path, json={})
            assert response.status_code == 401, (method, path, response.status_code)
            checked += 1
    assert checked >= 20


def test_public_endpoints_work_without_an_account(client: TestClient, db: Session) -> None:
    job = add_job(db, make_source(db), FakeEmbedder(), title="Backend Engineer")

    assert client.post("/search", json={"query": "backend"}).status_code == 200
    assert client.get(f"/jobs/{job.id}").status_code == 200
    assert client.get("/health").status_code == 200


def test_one_user_cannot_reach_another_users_data(app: Any, db: Session) -> None:
    """Real sign-ins for both, every kind of private record."""
    alice, mallory = TestClient(app), TestClient(app)
    alice_id = sign_up(alice)
    sign_up(mallory)
    job = add_job(db, make_source(db), FakeEmbedder(), title="Data Engineer")
    chat = alice.post("/me/agent/sessions").json()["id"]
    db.add(AgentMemory(user_id=alice_id, kind="fact", content="Alice's private plan"))
    alice.post("/me/interactions", json={"job_id": job.id, "type": "save"})
    alice.put("/me/preferences", json={"excluded_keywords": ["crypto"]})
    db.flush()
    memory = db.scalar(select(AgentMemory.id).where(AgentMemory.user_id == alice_id))

    assert mallory.get(f"/me/agent/sessions/{chat}/messages").status_code == 404
    assert mallory.post(f"/me/agent/sessions/{chat}/messages",
                        json={"message": "hi"}).status_code == 404  # fmt: skip
    stream = {"message": "hi", "client_message_id": "mallory-0001"}
    assert mallory.post(f"/me/agent/sessions/{chat}/stream", json=stream).status_code == 404
    assert mallory.delete(f"/me/agent/sessions/{chat}").status_code == 404
    assert mallory.put(f"/me/memories/{memory}",
                       json={"content": "Mine", "kind": "fact"}).status_code == 404  # fmt: skip
    assert mallory.delete(f"/me/memories/{memory}").status_code == 404
    mallory.delete("/me/memories")
    mallory.delete(f"/me/interactions/{job.id}")
    for path in ("/me/agent/sessions", "/me/memories", "/me/saved", "/me/interactions"):
        assert mallory.get(path).json() == [], path
    assert mallory.get("/me/profile").status_code == 404
    assert mallory.get("/me/preferences").json()["stated"]["excluded_keywords"] == []

    # Nothing of Alice's changed.
    assert db.get(AgentSession, chat) is not None
    assert db.scalar(select(func.count()).select_from(AgentMemory)) == 1
    assert db.scalar(select(func.count()).select_from(Interaction)) == 1
    assert alice.get("/me/preferences").json()["stated"]["excluded_keywords"] == ["crypto"]


# --- Cross-site requests ----------------------------------------------------------------------


def test_changes_from_other_sites_are_refused(client: TestClient) -> None:
    sign_up(client)

    evil = client.post("/me/agent/sessions", headers={"Origin": "https://evil.example"})
    ours = client.post("/me/agent/sessions", headers={"Origin": "http://localhost:3100"})
    reading = client.get("/me/agent/sessions", headers={"Origin": "https://evil.example"})

    assert evil.status_code == 403
    assert ours.status_code == 201
    assert reading.status_code == 200  # reading is harmless: the browser hides the answer


# --- Production -----------------------------------------------------------------------------


def test_production_needs_its_own_secret() -> None:
    with pytest.raises(ValidationError, match="JOBMATCH_JWT_SECRET"):
        Settings(environment="production", jwt_secret=None)
    with pytest.raises(ValidationError, match="JOBMATCH_JWT_SECRET"):
        Settings(environment="production", jwt_secret="too-short")
    assert Settings(environment="production", jwt_secret="s" * 32).environment == "production"
    with pytest.raises(ValidationError, match="JOBMATCH_JWT_SECRET"):
        Settings(environment="production", jwt_secret="")  # an empty line in .env


def test_an_empty_secret_locally_means_a_random_one(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JOBMATCH_JWT_SECRET", "")
    get_settings.cache_clear()
    try:
        assert accounts._secret() == accounts._PROCESS_SECRET
        assert len(accounts._PROCESS_SECRET) == 64
    finally:
        get_settings.cache_clear()


def test_production_cookie_is_secure(
    monkeypatch: pytest.MonkeyPatch, db: Session, embedder: FakeEmbedder
) -> None:
    monkeypatch.setenv("JOBMATCH_ENVIRONMENT", "production")
    monkeypatch.setenv("JOBMATCH_JWT_SECRET", "p" * 40)
    get_settings.cache_clear()
    try:

        def use_test_session() -> Iterator[Session]:
            yield db

        app = create_app()
        app.dependency_overrides[get_session] = use_test_session
        client = TestClient(app, base_url="https://testserver")
        response = client.post(
            "/auth/register", json={"email": "prod@example.com", "password": PASSWORD}
        )
        assert "secure" in response.headers["set-cookie"].lower()
        assert client.get("/me/memories").status_code == 200
        assert TestClient(app).get("/me/memories").status_code == 401
    finally:
        get_settings.cache_clear()


# --- Preferences, history, search, job pages --------------------------------------------------


def test_preferences_apply_to_search_for_the_signed_in_user(
    client: TestClient, app: Any, db: Session
) -> None:
    source = make_source(db)
    keep = add_job(db, source, FakeEmbedder(), title="Backend Engineer")
    drop = add_job(db, source, FakeEmbedder(), title="Backend Engineer, Crypto Exchange")
    sign_up(client)

    saved = client.put("/me/preferences", json={"excluded_keywords": ["Crypto"],
                                                 "remote_preference": "remote"})  # fmt: skip
    assert saved.status_code == 200
    assert saved.json()["stated"]["excluded_keywords"] == ["crypto"]

    mine = client.post("/search", json={"query": "backend engineer"}).json()
    anonymous = TestClient(app).post("/search", json={"query": "backend engineer"}).json()

    assert [r["id"] for r in mine["results"]] == [keep.id]
    assert mine["filters"]["exclude_keywords"] == ["crypto"]
    assert {r["id"] for r in anonymous["results"]} == {keep.id, drop.id}


def test_preferences_keep_the_rest_of_the_profile(
    client: TestClient, db: Session, embedder: FakeEmbedder
) -> None:
    user = sign_up(client)
    profile = CandidateProfile(target_titles=["Data Engineer"], skills=[{"name": "python"}])
    save_profile(db, user, profile, embedder)
    db.flush()

    client.put("/me/preferences", json={"locations": ["Lisbon"]})
    bad = client.put("/me/preferences", json={"salary_floor": 50000})

    assert client.get("/me/profile").json()["profile"]["target_titles"] == ["Data Engineer"]
    assert client.get("/me/preferences").json()["stated"]["locations"] == ["Lisbon"]
    assert bad.status_code == 422  # a salary needs its currency


def test_inferred_preferences_are_reported_separately(client: TestClient, db: Session) -> None:
    sign_up(client)
    source = make_source(db)
    jobs = [add_job(db, source, FakeEmbedder(), title=f"Job {n}") for n in range(3)]
    for job, kind in zip(jobs, ["save", "save", "dismiss"], strict=True):
        client.post("/me/interactions", json={"job_id": job.id, "type": kind})

    inferred = client.get("/me/preferences").json()["inferred"]

    assert inferred["saved"] == 2 and inferred["dismissed"] == 1 and inferred["active"]
    assert "hasn't yet been shown to improve" in inferred["note"]


def test_history_and_undo(client: TestClient, db: Session) -> None:
    sign_up(client)
    job = add_job(db, make_source(db), FakeEmbedder(), title="Platform Engineer")
    client.post("/me/interactions", json={"job_id": job.id, "type": "save"})
    client.post("/me/interactions", json={"job_id": job.id, "type": "save"})  # a double click
    client.post("/me/interactions", json={"job_id": job.id, "type": "view"})

    history = client.get("/me/interactions").json()
    assert [(h["type"], h["job"]["id"]) for h in history] == [("save", job.id)]
    assert [j["id"] for j in client.get("/me/saved").json()] == [job.id]

    assert client.delete(f"/me/interactions/{job.id}").status_code == 204
    assert client.get("/me/saved").json() == []
    assert client.get("/me/interactions").json() == []


def test_job_page(client: TestClient, db: Session) -> None:
    job = add_job(db, make_source(db), FakeEmbedder(), title="SRE", description="Keep it up.")

    page = client.get(f"/jobs/{job.id}").json()

    assert (page["title"], page["description"]) == ("SRE", "Keep it up.")
    assert page["required_skills"] is None  # not read yet: unknown, not "none"
    assert page["attribution"] is not None or page["source"]
    assert client.get("/jobs/999999999").status_code == 404


def test_a_trusted_proxy_network_covers_containers_with_changing_addresses(
    monkeypatch: Any,
) -> None:
    """docker-compose.prod.yml: the edge proxy and the web app sit in 172.30.0.0/24, and only
    the edge proxy is reachable from outside. It overwrites X-Forwarded-For."""
    from starlette.requests import Request

    from jobmatch_ai.api.deps import client_ip

    monkeypatch.setenv("JOBMATCH_TRUSTED_PROXIES", '["172.30.0.0/24"]')
    get_settings.cache_clear()

    def request(peer: str, forwarded: str) -> Request:
        headers = [(b"x-forwarded-for", forwarded.encode())]
        return Request({"type": "http", "client": (peer, 1), "headers": headers})

    try:
        assert client_ip(request("172.30.0.7", "203.0.113.9")) == "203.0.113.9"
        assert client_ip(request("172.30.0.7", "203.0.113.9, 172.30.0.5")) == "203.0.113.9"
        assert client_ip(request("172.30.1.7", "203.0.113.9")) == "172.30.1.7"  # outside it
        assert client_ip(request("172.30.0.7", "not-an-address")) == "not-an-address"
        assert client_ip(request("172.30.0.7", "")) == "172.30.0.7"
    finally:
        get_settings.cache_clear()


def test_a_malformed_trusted_proxy_entry_stops_the_start(monkeypatch: Any) -> None:
    import pytest
    from pydantic import ValidationError

    from jobmatch_ai.config import Settings

    with pytest.raises(ValidationError, match="trusted_proxies"):
        Settings(_env_file=None, trusted_proxies=["10.0.0.0/33"])
