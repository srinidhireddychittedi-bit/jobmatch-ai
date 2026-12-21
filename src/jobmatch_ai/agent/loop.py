"""The agent loop: one user message in, one checked reply out.

    prompt = rules + the user's data + recent conversation + the message
    repeat, at most MAX_MODEL_CALLS times:
        the model answers with tool calls -> validate, authorise, run, commit, confirm;
                                              send the results back
        the model answers with text       -> check it against the results:
                                              supported -> that's the answer
                                              not       -> say why, let it try once more
    if there is no supported answer: write one from the verified results (answers.compose)

Two things are kept apart: what happened (actions read back from the database after their
commit) and how it is told (the model's text). A write is committed as soon as it is
confirmed, so a later failure of the model can't lose it or hide it: the reply reports it
from the database. This is what went wrong in the original project, where a job was saved
and the user saw an error because the model's final message was malformed.

Hand-written, not a framework: the whole algorithm is `stream_turn`, and every limit is a
constant here.
"""

import json
import logging
import time
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, ValidationError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from jobmatch_ai.agent import answers, conversation
from jobmatch_ai.agent.letters import CoverLetter
from jobmatch_ai.agent.tools import TOOLS, Blocked, ToolContext, ToolError, as_text
from jobmatch_ai.db.models import AgentSession
from jobmatch_ai.ingest.skills import SkillMatcher
from jobmatch_ai.llm.base import (
    ChatClient,
    ChatTurn,
    LLMError,
    LLMUnavailableError,
    MalformedOutputError,
    Message,
    ToolCall,
    Usage,
)
from jobmatch_ai.llm.pricing import estimate_cost_usd
from jobmatch_ai.profile.extraction import find_skills
from jobmatch_ai.recommendations.service import JobCard, load_cards
from jobmatch_ai.search.service import SearchServices

logger = logging.getLogger(__name__)

MAX_MESSAGE_CHARS = 2000
MAX_TOOL_CALLS = 6  # per user message
MAX_MODEL_CALLS = 6  # per user message, including the correction
TURN_SECONDS = 60.0  # the whole turn
CALL_SECONDS = 25.0  # one model call
MAX_WAIT_SECONDS = 10.0  # longest wait when the provider asks us to slow down
MAX_TURN_TOKENS = 30_000  # input + output, all calls of one turn
MAX_OUTPUT_TOKENS = 1_200  # per call, reasoning included
TOOL_RESULT_CHARS = 5_000
JOBS_IN_FALLBACK = 5

Status = Literal["ok", "invalid", "blocked", "error", "repeated", "over_budget"]
Stopped = Literal[
    "answer", "no_llm", "provider_error", "malformed", "budget", "timeout", "ungrounded"
]


class TraceStep(BaseModel):
    tool: str
    arguments: Any
    status: Status
    result: Any
    latency_ms: int


class Action(BaseModel):
    """A change that the database confirmed after it was committed."""

    tool: str
    job_id: int | None
    text: str


class AgentReply(BaseModel):
    session_id: int
    message: str
    method: Literal["llm", "fallback"]  # who wrote `message`
    stopped: Stopped
    jobs: list[JobCard]  # the jobs the message mentions, as stored
    actions: list[Action]
    cover_letter: CoverLetter | None
    trace: list[TraceStep]
    notes: list[str]  # what was checked or left out
    model_calls: int
    tool_calls: int
    input_tokens: int
    output_tokens: int
    cost_usd: float  # estimate from the price list in llm/pricing.py
    latency_ms: int
    replayed: bool = False  # the same client_message_id was sent before
    message_id: int | None = None  # the stored answer, e.g. for feedback on it


def run_turn(
    session: Session,
    chat_id: int,
    user_id: int,
    message: str,
    services: SearchServices,
    llm: ChatClient | None,
    *,
    now: datetime | None = None,
    user_row_values: dict[str, Any] | None = None,
) -> AgentReply:
    """The whole turn at once. `stream_turn` yields each step as it finishes (for phase 6A)."""
    reply = None
    for item in stream_turn(
        session, chat_id, user_id, message, services, llm, now=now, user_row_values=user_row_values
    ):
        if isinstance(item, AgentReply):
            reply = item
    assert reply is not None  # stream_turn always ends with the reply
    return reply


def stream_turn(
    session: Session,
    chat_id: int,
    user_id: int,
    message: str,
    services: SearchServices,
    llm: ChatClient | None,
    *,
    now: datetime | None = None,
    user_row_values: dict[str, Any] | None = None,
) -> Iterator[TraceStep | AgentReply]:
    """The caller has claimed the conversation (conversation.claim) and releases it after."""

    started = time.monotonic()
    deadline = started + TURN_SECONDS
    now = now or datetime.now(UTC)
    chat = session.get_one(AgentSession, chat_id)
    message = message[:MAX_MESSAGE_CHARS]
    matcher = SkillMatcher(session)
    ctx = ToolContext(
        session=session, user_id=user_id, services=services, llm=llm, now=now,
        request=conversation.request_for(session, chat, message), matcher=matcher,
    )  # fmt: skip
    messages = conversation.build_prompt(
        session, chat, user_id, message, services.embedder, now, ctx.evidence
    )
    conversation.store(session, chat, "user", message, **(user_row_values or {}))
    if chat.title is None:
        chat.title = message[:80]
    session.commit()

    schemas = [tool.schema() for tool in TOOLS.values()]
    trace: list[TraceStep] = []
    asks: list[str] = []
    notes: list[str] = []
    usage = Usage()
    model = llm.model if llm else ""
    model_calls = tool_calls = repeats = 0
    seen: dict[str, TraceStep] = {}
    corrected = retried_malformed = False
    final: str | None = None
    stopped: Stopped = "no_llm" if llm is None else "budget"

    while llm is not None and model_calls < MAX_MODEL_CALLS:
        if time.monotonic() > deadline - 2:
            stopped = "timeout"
            break
        if usage.input_tokens + usage.output_tokens > MAX_TURN_TOKENS:
            stopped = "budget"
            break
        may_call = tool_calls < MAX_TOOL_CALLS and repeats < 2
        step_started = time.monotonic()
        try:
            model_calls += 1
            turn = _call(llm, messages, schemas, "auto" if may_call else "none", deadline)
        except MalformedOutputError:
            if retried_malformed:
                stopped = "malformed"
                break
            retried_malformed = True  # gpt-oss sometimes garbles a call; one more try
            messages.append({"role": "system", "content": "Your last output couldn't be read. "
                             "Answer in plain text, or make one valid tool call."})  # fmt: skip
            continue
        except LLMError as exc:
            logger.warning("agent model call failed", extra={"error": type(exc).__name__})
            stopped = "timeout" if time.monotonic() > deadline - 2 else "provider_error"
            break
        usage += turn.usage
        model = turn.model or model
        conversation.store(
            session, chat, "assistant", turn.content or None,
            tool_calls=[{"id": c.id, "name": c.name, "arguments": c.arguments}
                        for c in turn.tool_calls] or None,
            model=turn.model, input_tokens=turn.usage.input_tokens,
            output_tokens=turn.usage.output_tokens, latency_ms=_ms(step_started),
        )  # fmt: skip
        session.commit()

        if not turn.tool_calls:
            ctx.evidence.done = {c.tool for c in ctx.confirmed}
            problems = answers.problems(turn.content, ctx.evidence, matcher)
            if not problems:
                final, stopped = turn.content.strip(), "answer"
                break
            notes.append("Left out of an answer: " + "; ".join(problems[:5]) + ".")
            if corrected:
                stopped = "ungrounded"
                break
            corrected = True
            messages.append({"role": "assistant", "content": turn.content})
            retry = "Answer again using only tool results and the user's data, or call a tool."
            reason = "That answer was NOT shown, because: " + "; ".join(problems) + ". "
            messages.append({"role": "system", "content": reason + retry})
            continue

        messages.append(_assistant_message(turn))
        for call in turn.tool_calls:
            key = f"{call.name}:{_canonical(call.arguments)}"
            if key in seen:
                repeats += 1
                step = TraceStep(tool=call.name, arguments=call.arguments, status="repeated",
                                 result="Already done in this turn; see the result above.",
                                 latency_ms=0)  # fmt: skip
            else:
                step = execute(ctx, call, tool_calls)
                seen[key] = step
            tool_calls += 1
            if step.status == "blocked" and isinstance(step.result, dict):
                asks += [step.result["ask"]] if step.result.get("ask") else []
            trace.append(step)
            yield step
            content = as_text({"status": step.status, "result": step.result})[:TOOL_RESULT_CHARS]
            messages.append({"role": "tool", "tool_call_id": call.id, "name": call.name,
                             "content": content})  # fmt: skip
            conversation.store(
                session, chat, "tool", content, tool_call_id=call.id,
                tool_calls={"name": call.name, "status": step.status},
                latency_ms=step.latency_ms,
            )  # fmt: skip
            session.commit()

    if final:
        # An answer that lists jobs by title only still showed them, in the tool's order.
        job_ids = answers.cited_jobs(final, ctx.evidence) or ctx.listed
    else:
        job_ids = ctx.listed[:JOBS_IN_FALLBACK]
    method: Literal["llm", "fallback"] = "llm" if final else "fallback"
    if final is None:
        final = answers.compose(
            stopped,
            [c.text for c in ctx.confirmed],
            [s.result["error"] for s in trace if s.status == "error" and _writes(s.tool)
             and isinstance(s.result, dict)],
            asks,
            [f"#{i} {ctx.titles.get(i, '')}" for i in job_ids],
            ctx.facts,
            ctx.letter is not None,
        )  # fmt: skip
    reply = AgentReply(
        session_id=chat.id,
        message=final,
        method=method,
        stopped=stopped,
        jobs=load_cards(session, job_ids),
        actions=[Action(tool=c.tool, job_id=c.job_id, text=c.text) for c in ctx.confirmed],
        cover_letter=ctx.letter,
        trace=trace,
        notes=notes,
        model_calls=model_calls,
        tool_calls=tool_calls,
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
        cost_usd=round(estimate_cost_usd(model, usage), 6),
        latency_ms=_ms(started),
    )
    pending = next((s.tool for s in trace if s.status == "blocked" and isinstance(s.result, dict)
                    and s.result.get("ask")), None)  # fmt: skip
    stored = conversation.store(
        session, chat, "assistant", final,
        tool_calls={"final": True, "job_ids": job_ids, "pending": pending,
                    "reply": reply.model_dump(mode="json")},
    )  # fmt: skip
    session.commit()
    reply.message_id = stored.id
    if llm is not None and time.monotonic() < deadline - 15:
        conversation.summarise_if_long(session, chat, llm)
    yield reply


def execute(ctx: ToolContext, call: ToolCall, calls_made: int) -> TraceStep:
    """Validate, authorise and run one call. Never raises: every problem becomes a status
    that goes back to the model, so it can correct itself or tell the user."""
    started = time.monotonic()

    def step(status: Status, result: Any, arguments: Any = call.arguments) -> TraceStep:
        return TraceStep(tool=call.name, arguments=arguments, status=status, result=result,
                         latency_ms=_ms(started))  # fmt: skip

    if calls_made >= MAX_TOOL_CALLS:
        return step("over_budget", "No more tool calls in this turn. Answer with what you have.")
    tool = TOOLS.get(call.name)
    if tool is None:
        return step("invalid", f"There is no tool {call.name!r}.")
    try:
        args = tool.args.model_validate_json(call.arguments or "{}")
    except ValidationError as exc:
        errors = [{"field": ".".join(map(str, e["loc"])), "error": e["msg"]} for e in exc.errors()]
        return step("invalid", errors[:5])
    arguments = args.model_dump()
    session = ctx.session
    try:
        # A savepoint: a tool that fails halfway leaves nothing behind.
        with session.begin_nested():
            result = tool.handler(ctx, args)
        if tool.confirm is None:
            text = as_text(result)
            ctx.evidence.texts.append(text)
            if ctx.matcher is not None:  # skills named in titles and postings, not only extracted
                ctx.evidence.skills |= find_skills(text, ctx.matcher)
            return step("ok", result, arguments)
        session.commit()
        confirmed = tool.confirm(ctx, args)
        if confirmed is None:
            return step("error", {"error": "The change couldn't be confirmed."}, arguments)
        ctx.confirmed.append(confirmed)
        ctx.evidence.texts.append(confirmed.text)
        return step("ok", {**result, "confirmed": confirmed.text}, arguments)
    except Blocked as exc:
        logger.info("write blocked", extra={"tool": call.name})
        which = "Which job do you mean? Give its number or its place in the list."
        ask = which if exc.ambiguous else None
        return step("blocked", {"reason": str(exc), "ask": ask}, arguments)
    except ToolError as exc:
        return step("error", {"error": str(exc)}, arguments)
    except SQLAlchemyError as exc:
        session.rollback()
        logger.warning(
            "tool database error", extra={"tool": call.name, "error": type(exc).__name__}
        )
        return step(
            "error", {"error": "A database error stopped this. Nothing was changed."}, arguments
        )
    except Exception as exc:  # a tool must never end the turn
        session.rollback()
        logger.warning("tool failed", extra={"tool": call.name, "error": type(exc).__name__})
        return step("error", {"error": "This tool failed. Nothing was changed."}, arguments)


def _call(
    llm: ChatClient, messages: list[Message], tools: list[dict[str, Any]], choice: str,
    deadline: float,
) -> ChatTurn:  # fmt: skip
    """One model call, retried once if the provider asks us to wait briefly."""
    for attempt in (1, 2):
        left = deadline - time.monotonic()
        if left < 3:
            raise LLMError("no time left in this turn")
        try:
            return llm.chat(
                messages,
                tools,
                tool_choice=choice,
                max_tokens=MAX_OUTPUT_TOKENS,
                timeout=min(CALL_SECONDS, left),
            )
        except LLMUnavailableError as exc:
            wait = 1.0 if exc.retry_after is None else exc.retry_after
            if attempt == 2 or wait > min(MAX_WAIT_SECONDS, deadline - time.monotonic() - 5):
                raise
            time.sleep(wait)
    raise AssertionError("unreachable")


def _assistant_message(turn: ChatTurn) -> Message:
    return {
        "role": "assistant",
        "content": turn.content,
        "tool_calls": [
            {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": c.arguments}}
            for c in turn.tool_calls
        ],
    }


def _canonical(arguments: str) -> str:
    try:
        return json.dumps(json.loads(arguments or "{}"), sort_keys=True)
    except ValueError:
        return arguments


def _writes(name: str) -> bool:
    tool = TOOLS.get(name)
    return tool is not None and tool.writes


def _ms(since: float) -> int:
    return round((time.monotonic() - since) * 1000)
