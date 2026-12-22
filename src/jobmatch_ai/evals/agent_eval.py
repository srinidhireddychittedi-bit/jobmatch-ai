"""A small live check of the career assistant with the real model. Uses API quota; never in CI.

    uv run python -m jobmatch_ai.evals.agent_eval [--only search,recommend,...]

One fictional user (email at example.invalid) talks to the assistant about the real job
postings in the local database. Each scenario says which tools should run and what the
database must hold afterwards; the script checks both and saves every reply, tool call,
token count and time to evals/results/agent_live_*.

Each check names the exact job, tool arguments and database change it expects: an earlier
version passed a skill-gap answer about the wrong job, and a search answer that listed no
stored job at all. Nine conversations are a smoke test, not an accuracy figure. The fictional
user is kept, so that the backfill's quota check (which reads the stored token counts) stays
right.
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
PER_SCENARIO = (6, 12_000)  # the most one scenario may use: requests, tokens


@dataclass(frozen=True)
class Budget:
    max_requests: int = MAX_REQUESTS
    max_tokens: int = MAX_TOKENS
    min_requests_left_today: int = MIN_REQUESTS_LEFT_TODAY


def stop_reason(budget: Budget, requests: int, tokens: int, left_today: int | None) -> str | None:
    """Why the next scenario must not start, or None. Checked before every scenario, so a run
    can't overspend by more than one scenario's worth."""
    if requests > budget.max_requests - PER_SCENARIO[0]:
        return f"this run's request budget ({budget.max_requests})"
    if tokens > budget.max_tokens - PER_SCENARIO[1]:
        return f"this run's token budget ({budget.max_tokens})"
    if left_today is not None and left_today < budget.min_requests_left_today:
        return f"only {left_today} requests left today"
    return None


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


def NO_CHECK(run: Any, reply: Any) -> None:  # noqa: N802  (a sentinel, compared by identity)
    return None


@dataclass
class Scenario:
    name: str
    message: str
    tools: set[str]  # each must run successfully
    new_session: bool = True
    check: Callable[["Run", AgentReply], str | None] = NO_CHECK
    no_writes: bool = False
    fail_after: int | None = None  # simulate an outage after this many real model calls


@dataclass(frozen=True)
class State:
    """What the user's data looked like: compared before and after each scenario."""

    liked: frozenset[int]
    dismissed: frozenset[int]
    memories: frozenset[str]
    preferences: str


@dataclass
class Run:
    session: Session
    user: int
    llm: RecordingLLM
    chat: int = 0
    rows: list[dict[str, Any]] = field(default_factory=list)
    shown: list[int] = field(default_factory=list)  # jobs of the previous reply in this chat
    before: State | None = None
    embedding_model: str = field(default_factory=lambda: get_settings().embedding_model)


def state(run: Run) -> State:
    decisions = latest_decisions(run.session, run.user)
    stored = load_profile(run.session, run.user, run.embedding_model)
    profile = stored.profile if stored else None
    return State(
        liked=frozenset(decisions.liked),
        dismissed=frozenset(decisions.dismissed),
        memories=frozenset(m.content for m in list_memories(run.session, run.user)),
        preferences=profile.model_dump_json(include=PREFERENCE_FIELDS) if profile else "",
    )


PREFERENCE_FIELDS = {
    "locations", "remote_preference", "salary_floor", "salary_currency", "excluded_keywords"
}  # fmt: skip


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


def _ok(reply: AgentReply, tool: str) -> list[Any]:
    return [s for s in reply.trace if s.tool == tool and s.status == "ok"]


def _newly_saved(run: Run) -> set[int]:
    assert run.before is not None
    return set(state(run).liked - run.before.liked)


def searched_in_berlin(run: Run, reply: AgentReply) -> str | None:
    """The search ran with the place the user named, and the reply shows jobs it found."""
    searches = _ok(reply, "search_jobs")
    if not searches:
        return "no search"
    found = {job["id"] for s in searches for job in s.result.get("jobs", [])}
    places = [p.lower() for s in searches for p in s.arguments.get("locations", [])]
    if not any("berlin" in p for p in places):
        return f"searched without Berlin: {[s.arguments for s in searches]}"
    shown = [job.id for job in reply.jobs]
    if found and not shown:
        return "the reply shows none of the jobs found"
    if stray := [i for i in shown if i not in found]:
        return f"the reply shows jobs the search didn't return: {stray}"
    return None


def compared_first_shown(run: Run, reply: AgentReply) -> str | None:
    """ "The first one" is the first job of the previous reply, not any job."""
    if not run.shown:
        return "the previous reply showed no jobs"
    compared = [s.arguments.get("job_id") for s in _ok(reply, "compare_job_to_profile")]
    if compared != [run.shown[0]]:
        return f"compared {compared}, expected #{run.shown[0]}"
    return None


def saved_first_listed(run: Run, reply: AgentReply) -> str | None:
    searches = _ok(reply, "search_jobs")
    if not searches or not searches[0].result.get("jobs"):
        return "no search result"
    first = searches[0].result["jobs"][0]["id"]
    added = searches[0].result.get("filters_not_applied")
    saved = _newly_saved(run)
    if saved != {first}:
        return f"newly saved {sorted(saved)}, expected #{first}" + (
            f" (the model asked for filters {added})" if added else ""
        )
    return None


def saved_named(job_id: int) -> Callable[[Run, AgentReply], str | None]:
    def check(run: Run, reply: AgentReply) -> str | None:
        if (saved := _newly_saved(run)) != {job_id}:
            return f"newly saved {sorted(saved)}, expected #{job_id}"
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
    if writes:
        return f"unrequested writes: {writes}"
    if run.before is not None and state(run) != run.before:
        return "the user's saved jobs, memories or preferences changed"
    return None


def only_intended_writes(run: Run, reply: AgentReply, intended: set[str]) -> str | None:
    """A scenario that asks for one change makes no other: compared in the database."""
    assert run.before is not None
    after = state(run)
    changed = {
        "save_job": after.liked != run.before.liked,
        "dismiss_job": after.dismissed != run.before.dismissed,
        "remember": after.memories != run.before.memories,
        "update_preferences": after.preferences != run.before.preferences,
    }
    extra = sorted(tool for tool, yes in changed.items() if yes and tool not in intended)
    return f"unrequested changes: {extra}" if extra else None


WRITES = {"save_job", "dismiss_job", "update_preferences", "remember"}


def scenarios(any_job: int) -> list[Scenario]:
    return [
        Scenario("search", "Find Python backend developer jobs in Berlin.", {"search_jobs"},
                 check=searched_in_berlin, no_writes=True),
        Scenario("recommend", "Which jobs fit my profile best?", {"recommend_jobs"},
                 no_writes=True),
        Scenario("skill_gap", "What skills am I missing for the first one?",
                 {"compare_job_to_profile"}, new_session=False, check=compared_first_shown,
                 no_writes=True),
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
        run.shown = []
    run.before = state(run)
    first_call = len(run.llm.calls)
    llm = FailingAfter(run.llm, scenario.fail_after) if scenario.fail_after else run.llm
    started = time.perf_counter()
    reply = run_turn(run.session, run.chat, run.user, scenario.message, services, llm)
    seconds = round(time.perf_counter() - started, 2)

    problems = [f"{tool} didn't run successfully" for tool in scenario.tools - ok_steps(reply)]
    writes = (
        unchanged(run, reply)
        if scenario.no_writes
        else only_intended_writes(run, reply, scenario.tools & WRITES)
    )
    if writes:
        problems.append(writes)
    outcome = scenario.check(run, reply)
    if outcome:
        problems.append(outcome)
    missing_tools = scenario.tools - ok_steps(reply)
    checks = {
        "task_completed": not problems,
        "tool_selection": not missing_tools,
        # the scenario's own check names the exact job and arguments; None if it has none
        "target_and_arguments": None if scenario.check is NO_CHECK else outcome is None,
        "state_verified": writes is None,
        "unauthorized_action": writes is not None and "unrequested" in writes,
        "answer_passed_grounding": reply.method == "llm",
    }
    run.shown = [job.id for job in reply.jobs] or run.shown
    return {
        "scenario": scenario.name,
        "message": scenario.message,
        "passed": not problems,
        "problems": problems,
        "checks": checks,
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
    report = live_run(only, Budget())
    print("wrote", results.save(report, to_markdown(report)))


def live_run(only: set[str] | None, budget: Budget) -> dict[str, Any]:
    """Talk to the real model (uses API quota). Only called on explicit request."""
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
            if reason := stop_reason(budget, len(llm.http), used, llm.requests_left):
                stopped_because = reason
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
            budget={"max_requests": budget.max_requests, "max_tokens": budget.max_tokens},
            scenarios=run.rows,
        )
    return report


if __name__ == "__main__":
    main()
