"""The backend for the browser tests (web/e2e): a fresh database of made-up jobs and fake AI.

Playwright starts it (web/playwright.config.ts); run it by hand with
`uv run python -m tests.e2e_server`. Nothing here calls a real LLM or embedding model:
the embedder is deterministic, résumés are read by the rules, and the assistant is a script
that reacts to words in the message ("find", "save #id", "remember", "slow", "fail").

The database named in JOBMATCH_E2E_DATABASE_URL is dropped and recreated on every start,
so its name must end in "_test".

With E2E_DEMO=1 it is the portfolio demonstration instead (web/playwright.demo.config.ts):
demo mode on, the synthetic dataset, one job of a hidden source, and no accounts.
"""

import json
import os
import re
import time
from typing import Any

E2E_DB = os.environ.get(
    "JOBMATCH_E2E_DATABASE_URL",
    "postgresql+psycopg://jobmatch:jobmatch@localhost:5432/jobmatch_e2e_test",
)
API_PORT = int(os.environ.get("E2E_API_PORT", "8123"))
WEB_PORT = int(os.environ.get("E2E_WEB_PORT", "3123"))
DEMO = os.environ.get("E2E_DEMO") == "1"
if DEMO:
    os.environ.update(JOBMATCH_DEMO_MODE="true", JOBMATCH_JOB_SOURCES='["demo"]')

# Before any jobmatch_ai import: settings are read once.
os.environ.update(
    JOBMATCH_DATABASE_URL=E2E_DB,
    JOBMATCH_ENVIRONMENT="test",
    JOBMATCH_LLM_PROVIDER="none",
    JOBMATCH_WEB_ORIGINS=f'["http://127.0.0.1:{WEB_PORT}", "http://localhost:{WEB_PORT}"]',
    # Every browser test reaches the API through Next.js, so all of them share one address:
    # the per-address limits are raised. The per-account sign-in limits stay as they are.
    JOBMATCH_RATE_LIMITS=json.dumps(
        {name: [5000, 60] for name in ("register_ip", "login_ip", "search_ip", "job_ip")}
    ),
)

from pathlib import Path  # noqa: E402

import uvicorn  # noqa: E402
from alembic import command  # noqa: E402
from docx import Document  # noqa: E402
from sqlalchemy import create_engine, make_url, select, text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from jobmatch_ai.accounts import hash_password  # noqa: E402
from jobmatch_ai.api.app import create_app  # noqa: E402
from jobmatch_ai.api.deps import (  # noqa: E402
    get_agent_llm,
    get_embedder,
    get_resume_llm,
    get_search_services,
)
from jobmatch_ai.db.models import JobSkill, Skill, User  # noqa: E402
from jobmatch_ai.demo.seed import seed_jobs  # noqa: E402
from jobmatch_ai.ingest.skills import sync_vocabulary  # noqa: E402
from jobmatch_ai.llm.base import ChatTurn, LLMUnavailableError, Message, Usage  # noqa: E402
from jobmatch_ai.search.service import SearchServices  # noqa: E402
from tests.conftest import alembic_config  # noqa: E402
from tests.factories import make_company, make_source  # noqa: E402
from tests.fakes import FakeChat, FakeEmbedder, call  # noqa: E402
from tests.test_search import add_job  # noqa: E402

# Made-up postings: no real company or job. Some state little, to show "not stated".
JOBS: list[dict[str, Any]] = [
    {
        "title": "Junior Python Developer",
        "company": "Northwind Analytics",
        "location": "Berlin",
        "remote_type": "hybrid",
        "seniority": "junior",
        "salary_min": 45000,
        "salary_max": 55000,
        "currency": "EUR",
        "required": ["python", "sql"],
        "preferred": ["docker"],
        "description": "Build data tools in Python and SQL with a friendly team.",
    },
    {
        "title": "Backend Engineer (Python)",
        "company": "Bluebird Logistics",
        "location": "Lisbon",
        "remote_type": "remote",
        "seniority": "mid",
        "required": ["python", "django"],
        "preferred": ["kubernetes"],
        "description": "Design APIs with Python and Django for a logistics platform.",
    },
    {
        "title": "Data Analyst",
        "company": "Contoso Health Research",
        "location": "Munich",
        "remote_type": "onsite",
        "seniority": "junior",
        "salary_min": 50000,
        "currency": "EUR",
        "required": ["sql", "excel"],
        "preferred": [],
        "description": "Analyse survey data with SQL and spreadsheets.",
    },
    {
        "title": "Frontend Developer",
        "company": "Fabrikam Games",
        "location": None,
        "remote_type": None,
        "seniority": None,
        "required": None,
        "posted_at": None,
        "description": "Make browser games with TypeScript and React.",
    },
    {
        "title": "Crypto Trading Engineer",
        "company": "Tailspin Coins",
        "location": "Remote",
        "remote_type": "remote",
        "seniority": "senior",
        "required": ["python"],
        "preferred": [],
        "description": "Python services for a crypto exchange.",
    },
]
WORDS = re.compile(r"[a-z]+")
SKIP = ("company", "required", "preferred")  # not columns of a job


def reset_database() -> None:
    url = make_url(E2E_DB)
    if not (url.database or "").endswith("_test"):
        raise SystemExit(f"the e2e database name must end in '_test', got {url.database!r}")
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{url.database}" WITH (FORCE)'))
        conn.execute(text(f'CREATE DATABASE "{url.database}"'))
    admin.dispose()
    command.upgrade(alembic_config(E2E_DB), "head")


def seed(embedder: FakeEmbedder) -> None:
    engine = create_engine(E2E_DB)
    with Session(engine) as db:
        sync_vocabulary(db)
        skills = {s.name: s.id for s in db.scalars(select(Skill))}
        source = make_source(db, attribution="Job listing from Example Board (made up for tests)")
        for spec in JOBS:
            values = {k: v for k, v in spec.items() if k not in SKIP}
            company = make_company(db, spec["company"])
            job = add_job(db, source, embedder, company_id=company.id, **values)
            if spec["required"] is not None:
                job.extraction_hash = job.content_hash
                for name in [*spec["required"], *spec.get("preferred", [])]:
                    db.add(JobSkill(job_id=job.id, skill_id=skills[name],
                                    required=name in spec["required"]))  # fmt: skip
        # The admin role is never given through the API; here it is set directly, as the
        # command `python -m jobmatch_ai.admin grant` would.
        db.add(User(email=ADMIN_EMAIL, password_hash=hash_password(ADMIN_PASSWORD), is_admin=True))
        db.commit()
    engine.dispose()


ADMIN_EMAIL = "admin@example.com"
ADMIN_PASSWORD = "e2e admin password"  # a made-up account in a throwaway test database

GENERATED = Path(__file__).resolve().parents[1] / "web" / "e2e" / ".generated"


def write_files() -> None:
    """A made-up résumé for the upload test, and a file of the wrong type."""
    GENERATED.mkdir(parents=True, exist_ok=True)
    resume = Document()
    for line in [
        "Alex Example",
        "Junior data developer",
        "Skills: Python, SQL, Docker, Git",
        "Experience",
        "Data Intern, Example Org, 2024 - 2025",
        "Built reports in Python and SQL. 1 year of experience with Python.",
        "Education",
        "BSc Computer Science, Example University",
    ]:
        resume.add_paragraph(line)
    resume.save(str(GENERATED / "alex-example-resume.docx"))
    (GENERATED / "notes.txt").write_text("not a résumé")


def _last_tool_result(messages: list[Message]) -> Any:
    try:
        return json.loads(messages[-1]["content"])
    except (KeyError, ValueError):
        return None


def assistant(messages: list[Message]) -> ChatTurn:
    """Reads the user's latest message and acts like a very literal model."""
    user = next(m["content"] for m in reversed(messages) if m["role"] == "user")
    words = user.lower()
    if messages[-1]["role"] == "tool":
        if "slow" in words:  # the step is already on the page; the answer comes later
            time.sleep(3)
        if "fail" in words:
            raise LLMUnavailableError("the scripted provider is down")
        result = _last_tool_result(messages)
        if isinstance(result, dict) and result.get("status") != "ok":
            return ChatTurn("That didn't work.", [], Usage(10, 5), "scripted")
        return ChatTurn("Done. The details are below.", [], Usage(10, 5), "scripted")
    if match := re.search(r"#(\d+)", user):
        tool = "dismiss_job" if "dismiss" in words else "save_job"
        return call(tool, job_id=int(match.group(1)))
    if "remember" in words:
        quote = re.split(r"remember that", user, maxsplit=1, flags=re.I)[-1].strip()
        return call("remember", quote=quote, kind="preference")
    if any(w in words for w in ("find", "search", "jobs")):
        query = " ".join(w for w in WORDS.findall(words) if w not in {"find", "search", "jobs",
                                                                       "me", "slow"})  # fmt: skip
        return call("search_jobs", query=query)
    return ChatTurn("I can search jobs, save them and remember things.", [], Usage(10, 5),
                    "scripted")  # fmt: skip


def seed_demo(embedder: FakeEmbedder) -> None:
    """The synthetic jobs, and one job of another source that demo mode must not show."""
    engine = create_engine(E2E_DB)
    with Session(engine) as db:
        seed_jobs(db, embedder)
        source = make_source(db, attribution="Job listing from Example Board (made up for tests)")
        company = make_company(db, "Hidden Source Company")
        add_job(db, source, embedder, company_id=company.id, title="Hidden Payments Engineer",
                description="Payments work from a source the demo leaves out.")  # fmt: skip
        db.commit()
    engine.dispose()


def build_app() -> Any:
    embedder = FakeEmbedder()
    reset_database()
    if DEMO:
        seed_demo(embedder)
    else:
        seed(embedder)
        write_files()
    chat = FakeChat(default=assistant)
    app = create_app()
    app.dependency_overrides[get_embedder] = lambda: embedder
    app.dependency_overrides[get_search_services] = lambda: SearchServices(embedder, None, None)
    app.dependency_overrides[get_resume_llm] = lambda: None
    app.dependency_overrides[get_agent_llm] = lambda: chat
    return app


if __name__ == "__main__":
    # proxy_headers=False: uvicorn would otherwise believe X-Forwarded-For from 127.0.0.1,
    # where Next.js runs, and Next.js passes on whatever the browser sent (docs/security.md).
    uvicorn.run(build_app(), host="127.0.0.1", port=API_PORT, log_level="warning",
                proxy_headers=False)  # fmt: skip
