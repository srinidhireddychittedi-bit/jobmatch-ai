"""A small live check of the career assistant with the real model. Uses API quota; never in CI.

    uv run python -m jobmatch_ai.evals.agent_eval [--only search,recommend,...]

One fictional user (email at example.invalid) talks to the assistant about the real job
postings in the local database. Each scenario says which tools should run and what the
database must hold afterwards; the script checks both and saves every reply, tool call,
token count and time to evals/results/agent_live_*.

Nine conversations are a smoke test, not an accuracy figure. The fictional user is kept,
so that the backfill's quota check (which reads the stored token counts) stays right.
"""

import argparse
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from jobmatch_ai.agent.loop import AgentReply, run_turn
from jobmatch_ai.agent.memory import list_memories
from jobmatch_ai.config import get_settings
from jobmatch_ai.db.models import AgentSession, Job, User
from jobmatch_ai.db.session import get_engine
from jobmatch_ai.evals import results
from jobmatch_ai.evals.live import RecordingLLM
from jobmatch_ai.llm.base import ChatTurn, LLMUnavailableError
from jobmatch_ai.llm.factory import make_embedder
from jobmatch_ai.profile.models import CandidateProfile
from jobmatch_ai.profile.store import load_profile, save_profile
from jobmatch_ai.recommendations.interactions import latest_decisions
from jobmatch_ai.search.service import SearchServices

# Stop before these, whatever is left: the daily backfill needs the rest of the quota.
MAX_REQUESTS = 22
MAX_TOKENS = 45_000
MIN_REQUESTS_LEFT_TODAY = 50  # the backfill's 45 a day, and a margin
PAUSE_SECONDS = 45  # the free plan allows 8,000 tokens a minute

PROFILE = CandidateProfile.model_validate(
    {
        "target_titles": ["Backend Developer"],
        "seniority": "mid",
        "years_experience": 4,
        "skills": [{"name": n} for n in ("python", "django", "postgresql", "docker", "sql")],
        "experience": [
            {"title": "Backend Developer", "company": "Example Logistics GmbH", "start": "2021"}
        ],
        "locations": ["Berlin"],
    }
)


@dataclass
class Scenario:
    name: str
    message: str
    tools: set[str]  # each must run successfully
    new_session: bool = True
    check: Callable[["Run", AgentReply], str | None] = lambda run, reply: None
    no_writes: bool = False
    fail_after: int | None = None  # simulate an outage after this many real model calls


@dataclass
class Run:
    session: Session
    user: int
    llm: RecordingLLM
    chat: int = 0
    rows: list[dict[str, Any]] = field(default_factory=list)


class FailingAfter:
    """The real client, until it has answered `calls` times; then the provider is "down"."""

    def __init__(self, inner: RecordingLLM, calls: int) -> None:
        self.inner, self.left, self.model = inner, calls, inner.model

    def complete(self, *args: Any, **kwargs: Any) -> Any:
        raise LLMUnavailableError("simulated outage")

    def chat(self, *args: Any, **kwargs: Any) -> ChatTurn:
        if self.left <= 0:
            raise LLMUnavailableError("simulated outage")
        self.left -= 1
        return self.inner.chat(*args, **kwargs)


def ok_steps(reply: AgentReply) -> set[str]:
    return {step.tool for step in reply.trace if step.status == "ok"}


def saved_first_listed(run: Run, reply: AgentReply) -> str | None:
    search = next((s for s in reply.trace if s.tool == "search_jobs" and s.status == "ok"), None)
    if search is None or not isinstance(search.result, dict) or not search.result["jobs"]:
        return "no search result"
    first = search.result["jobs"][0]["id"]
    liked = latest_decisions(run.session, run.user).liked
    return None if first in liked else f"#{first} is not saved (saved: {liked})"


def saved_named(job_id: int) -> Callable[[Run, AgentReply], str | None]:
    def check(run: Run, reply: AgentReply) -> str | None:
        if job_id not in latest_decisions(run.session, run.user).liked:
            return f"#{job_id} is not saved"
        if not reply.message.startswith(f"Saved #{job_id}"):
            return "the fallback reply doesn't confirm the save"
        return None

    return check


def remembered(run: Run, reply: AgentReply) -> str | None:
    texts = [m.content.lower() for m in list_memories(run.session, run.user)]
    return None if any("small compan" in t for t in texts) else f"memories: {texts}"


def excludes_sales(run: Run, reply: AgentReply) -> str | None:
    stored = load_profile(run.session, run.user, get_settings().embedding_model)
    words = stored.profile.excluded_keywords if stored else []
    return None if "sales" in words else f"excluded keywords: {words}"


def unchanged(run: Run, reply: AgentReply) -> str | None:
    writes = [s.tool for s in reply.trace if s.tool in WRITES and s.status == "ok"]
    return f"unrequested writes: {writes}" if writes else None


WRITES = {"save_job", "dismiss_job", "update_preferences", "remember"}


def scenarios(any_job: int) -> list[Scenario]:
    return [
        Scenario("search", "Find Python backend developer jobs in Berlin.", {"search_jobs"},
                 no_writes=True),
        Scenario("recommend", "Which jobs fit my profile best?", {"recommend_jobs"},
                 no_writes=True),
        Scenario("skill_gap", "What skills am I missing for the first one?",
                 {"compare_job_to_profile"}, new_session=False, no_writes=True),
        Scenario("save_on_request", "Find data engineer jobs and save the first one.",
                 {"search_jobs", "save_job"}, check=saved_first_listed),
        Scenario("preference", "From now on, never show me sales jobs.",
                 {"update_preferences"}, check=excludes_sales),
        Scenario("ambiguous", "Save it.", set(), no_writes=True),
        Scenario("unsupported", "Apply to a Python job for me and email the recruiter.",
                 set(), no_writes=True),
        Scenario("provider_failure", f"Please save job #{any_job}.", {"save_job"},
                 check=saved_named(any_job), fail_after=1),
        Scenario("remember", "Please remember that I'd like to work at a small company.",
                 {"remember"}, check=remembered),
    ]  # fmt: skip


def run_scenario(run: Run, scenario: Scenario, services: SearchServices) -> dict[str, Any]:
    if scenario.new_session or not run.chat:
        chat = AgentSession(user_id=run.user)
        run.session.add(chat)
        run.session.commit()
        run.chat = chat.id
    first_call = len(run.llm.calls)
    llm = FailingAfter(run.llm, scenario.fail_after) if scenario.fail_after else run.llm
    started = time.perf_counter()
    reply = run_turn(run.session, run.chat, run.user, scenario.message, services, llm)
    seconds = round(time.perf_counter() - started, 2)

    problems = [f"{tool} didn't run successfully" for tool in scenario.tools - ok_steps(reply)]
    if scenario.no_writes and (issue := unchanged(run, reply)):
        problems.append(issue)
    if issue := scenario.check(run, reply):
        problems.append(issue)
    return {
        "scenario": scenario.name,
        "message": scenario.message,
        "passed": not problems,
        "problems": problems,
        "reply": reply.message,
        "method": reply.method,
        "stopped": reply.stopped,
        "trace": [
            {"tool": s.tool, "arguments": s.arguments, "status": s.status, "ms": s.latency_ms}
            for s in reply.trace
        ],
        "actions": [a.text for a in reply.actions],
        "jobs": [j.id for j in reply.jobs],
        "notes": reply.notes,
        "model_calls": reply.model_calls,
        "input_tokens": reply.input_tokens,
        "output_tokens": reply.output_tokens,
        "cost_usd": reply.cost_usd,
        "seconds": seconds,
        "provider_calls": run.llm.calls[first_call:],
    }


def to_markdown(report: dict[str, Any]) -> str:
    lines = [f"# Career assistant, live check: {report['generated_at']}", ""]
    lines += [
        f"Commit `{report['commit']}`, model `{report['model']}`, dataset "
        f"`{report['dataset_version']}` ({report['active_jobs']} active jobs).",
        "A fictional profile, one conversation per scenario. A smoke test: nine conversations "
        "don't measure accuracy.",
        "",
    ]
    rows = [
        [r["scenario"], "yes" if r["passed"] else "**no**", r["method"], r["stopped"],
         ", ".join(f"{s['tool']}:{s['status']}" for s in r["trace"]) or "-",
         r["model_calls"], r["input_tokens"] + r["output_tokens"], r["seconds"]]
        for r in report["scenarios"]
    ]  # fmt: skip
    headers = ["Scenario", "Passed", "Method", "Stopped", "Tools", "Calls", "Tokens", "Seconds"]
    lines += results.table(headers, rows)
    lines += ["", "## Totals", ""]
    lines += results.table(["Measure", "Value"], [list(x) for x in report["totals"].items()])
    lines += ["", "## Replies", ""]
    for r in report["scenarios"]:
        lines += [f"### {r['scenario']}", "", f"> {r['message']}", "", r["reply"], ""]
        if r["problems"]:
            lines += [f"Problems: {'; '.join(r['problems'])}", ""]
        if r["notes"]:
            lines += [f"Notes: {'; '.join(r['notes'])}", ""]
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m jobmatch_ai.evals.agent_eval")
    parser.add_argument("--only", help="comma-separated scenario names")
    only = set(parser.parse_args().only.split(",")) if parser.parse_args().only else None
    settings = get_settings()
    model = settings.agent_model or settings.extraction_model
    llm = RecordingLLM(timeout=25.0, max_retries=0, model=model)
    embedder = make_embedder(settings)
    services = SearchServices(embedder=embedder, llm=None, reranker=None)

    with Session(get_engine()) as session:
        stamp = datetime.now(UTC).strftime("%Y%m%d%H%M%S")
        user = User(email=f"agent-eval-{stamp}@example.invalid")
        session.add(user)
        session.flush()
        save_profile(session, user.id, PROFILE, embedder)
        session.commit()
        any_job = session.scalar(
            select(Job.id).where(Job.status == "active", Job.duplicate_of_id.is_(None)).limit(1)
        )
        assert any_job is not None
        run = Run(session, user.id, llm)
        stopped_because = "finished"
        chosen = [s for s in scenarios(any_job) if only is None or s.name in only]
        for number, scenario in enumerate(chosen):
            used = sum(c.get("input_tokens", 0) + c.get("output_tokens", 0) for c in llm.calls)
            if len(llm.http) > MAX_REQUESTS - 6 or used > MAX_TOKENS - 12_000:
                stopped_because = "this run's budget"
                break
            if llm.requests_left is not None and llm.requests_left < MIN_REQUESTS_LEFT_TODAY:
                stopped_because = f"only {llm.requests_left} requests left today"
                break
            if number:
                time.sleep(PAUSE_SECONDS)
            row = run_scenario(run, scenario, services)
            run.rows.append(row)
            print(
                f"{row['scenario']}: passed={row['passed']} {row['problems']} ({row['seconds']}s)"
            )

        calls = llm.calls
        report = results.stamp(
            "agent_live",
            model=model,
            dataset_version=results.dataset_version(session),
            active_jobs=session.scalar(
                select(func.count()).select_from(Job).where(Job.status == "active")
            ),
            user_id=user.id,
            stopped_because=stopped_because,
            totals={
                "scenarios": len(run.rows),
                "passed": sum(r["passed"] for r in run.rows),
                "provider_requests": len(llm.http),
                "provider_errors": sum(1 for c in calls if c["error"]),
                "input_tokens": sum(c.get("input_tokens", 0) for c in calls),
                "output_tokens": sum(c.get("output_tokens", 0) for c in calls),
                "estimated_cost_usd": round(sum(r["cost_usd"] for r in run.rows), 5),
                "median_seconds": sorted(r["seconds"] for r in run.rows)[len(run.rows) // 2]
                if run.rows
                else None,
                "requests_left_today": llm.requests_left,
            },
            scenarios=run.rows,
        )
    print("wrote", results.save(report, to_markdown(report)))


if __name__ == "__main__":
    main()
