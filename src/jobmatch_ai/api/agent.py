"""The career assistant's conversations, and what it remembers. Logic: jobmatch_ai/agent/.

  POST   /me/agent/sessions                  start a conversation
  GET    /me/agent/sessions                  list them
  DELETE /me/agent/sessions/{id}             delete one with all its messages
  POST   /me/agent/sessions/{id}/messages    send a message, get the checked reply
  POST   /me/agent/sessions/{id}/stream      the same, as Server-Sent Events, step by step
  GET    /me/agent/sessions/{id}/messages    the stored messages and tool calls
  GET    /me/memories                        what the assistant remembers
  PUT    /me/memories/{id}                   correct a memory
  DELETE /me/memories/{id}, /me/memories     forget one, or everything

All of them need sign-in. A conversation or memory of another user answers 404, the same as
one that doesn't exist, so ids can't be probed.
"""

import json
import logging
import queue
import threading
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager
from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Path
from fastapi.sse import KEEPALIVE_COMMENT, EventSourceResponse, format_sse_event
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError

from jobmatch_ai import ratelimit
from jobmatch_ai.agent import conversation
from jobmatch_ai.agent.loop import (
    MAX_MESSAGE_CHARS,
    TURN_SECONDS,
    AgentReply,
    TraceStep,
    run_turn,
    stream_turn,
)
from jobmatch_ai.agent.memory import embed, list_memories
from jobmatch_ai.api.deps import AgentLLM, CurrentUserId, DbSession, SearchServicesDep
from jobmatch_ai.api.errors import ApiError
from jobmatch_ai.config import get_settings
from jobmatch_ai.db.models import AgentMemory, AgentMessage, AgentSession
from jobmatch_ai.db.session import get_session_opener
from jobmatch_ai.llm.base import ChatClient
from jobmatch_ai.search.service import SearchServices

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/me", tags=["assistant"])
Id = Annotated[int, Path(ge=1, le=2**63 - 1)]


class SessionOut(BaseModel):
    id: int
    title: str | None
    created_at: datetime


class MessageIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=MAX_MESSAGE_CHARS)
    # Optional. Send a new random id with each message; if the request is repeated (a retry
    # after a lost connection), the stored reply comes back and nothing runs twice.
    client_message_id: str | None = Field(None, pattern=r"^[A-Za-z0-9_-]{8,64}$")


class StoredMessage(BaseModel):
    id: int
    role: str
    content: str | None
    tool_calls: Any
    created_at: datetime


class MemoryOut(BaseModel):
    id: int
    kind: str
    content: str
    created_at: datetime


class MemoryIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str = Field(min_length=3, max_length=300)
    kind: Literal["preference", "fact"]


STILL_ANSWERING = ApiError(409, "The assistant is still answering the previous message.", "busy")


def _admit(db: DbSession, user_id: int) -> None:
    """Before a new turn: at most `max_concurrent_turns` running for one user at once (each
    holds a thread and an LLM connection), then the per-user message limits. Replays of an
    already answered message don't come here: a retry costs nothing."""
    running = db.scalar(
        select(func.count()).where(
            AgentSession.user_id == user_id, AgentSession.busy_until > datetime.now(UTC)
        )
    )
    if (running or 0) >= get_settings().max_concurrent_turns:
        raise ApiError(
            429, "Other conversations are still being answered. Wait for one to finish.",
            "too_many_turns", headers={"Retry-After": "10"},
        )  # fmt: skip
    who = f"user:{user_id}"
    ratelimit.hit(db, "agent_message_user", who)
    ratelimit.hit(db, "agent_day_user", who)
    db.commit()


def _chat(db: DbSession, user_id: int, session_id: int) -> AgentSession:
    found = db.get(AgentSession, session_id)
    if found is None or found.user_id != user_id:
        raise ApiError(404, "Conversation not found.", "not_found")
    return found


@router.post("/agent/sessions", status_code=201)
def create_session(db: DbSession, user_id: CurrentUserId) -> SessionOut:
    chat = AgentSession(user_id=user_id)
    db.add(chat)
    db.commit()
    return SessionOut.model_validate(chat, from_attributes=True)


@router.get("/agent/sessions")
def list_sessions(db: DbSession, user_id: CurrentUserId) -> list[SessionOut]:
    rows = db.scalars(
        select(AgentSession).where(AgentSession.user_id == user_id).order_by(AgentSession.id.desc())
    )
    return [SessionOut.model_validate(row, from_attributes=True) for row in rows]


@router.delete("/agent/sessions/{session_id}", status_code=204)
def delete_session(session_id: Id, db: DbSession, user_id: CurrentUserId) -> None:
    db.delete(_chat(db, user_id, session_id))
    db.commit()


@router.post("/agent/sessions/{session_id}/messages")
def send_message(
    session_id: Id,
    body: MessageIn,
    db: DbSession,
    user_id: CurrentUserId,
    services: SearchServicesDep,
    llm: AgentLLM,
) -> AgentReply:
    """One turn. Without an AI service the reply is a short automatic one (`method: fallback`).

    The message, the short profile, relevant memories and tool results are sent to the
    configured LLM provider. Every change the assistant made is listed in `actions`, as
    read from the database; `trace` shows every tool call, including blocked ones.
    """
    chat = _chat(db, user_id, session_id)
    if body.client_message_id and (earlier := _replay(db, chat, body.client_message_id)):
        return earlier
    _admit(db, user_id)
    if not conversation.claim(db, chat, datetime.now(UTC), TURN_SECONDS + 30):
        raise STILL_ANSWERING
    try:
        return run_turn(
            db, chat.id, user_id, body.message, services, llm,
            user_row_values={"client_message_id": body.client_message_id},
        )  # fmt: skip
    except IntegrityError:  # the same client_message_id arrived twice at once
        db.rollback()
        raise ApiError(409, "This message is already being answered.", "busy") from None
    finally:
        conversation.release(db, chat)


class StreamIn(MessageIn):
    # Required here: a dropped stream is retried with the same id, and must not run twice.
    client_message_id: str = Field(pattern=r"^[A-Za-z0-9_-]{8,64}$")


SSE_HEADERS = {"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"}
PING_SECONDS = 15.0
Opener = Callable[[], AbstractContextManager[Any]]


def _event(name: str, data: Any) -> bytes:
    text = data.model_dump_json() if hasattr(data, "model_dump_json") else json.dumps(data)
    return format_sse_event(event=name, data_str=text)


def _step(step: TraceStep) -> dict[str, Any]:
    """What the page shows while it waits. The result stays out: it can hold a whole posting,
    and the final reply carries what the user needs."""
    return {"tool": step.tool, "status": step.status, "latency_ms": step.latency_ms}


def _work(
    opener: Opener, chat_id: int, user_id: int, body: StreamIn, services: SearchServices,
    llm: ChatClient | None, out: "queue.Queue[bytes | None]",
) -> None:  # fmt: skip
    """Runs the turn in its own thread and database session, to the end, even if nobody is
    listening any more: then a retry with the same id finds the finished reply."""
    with opener() as session:
        try:
            for item in stream_turn(
                session, chat_id, user_id, body.message, services, llm,
                user_row_values={"client_message_id": body.client_message_id},
            ):  # fmt: skip
                if isinstance(item, TraceStep):
                    out.put(_event("step", _step(item)))
                else:
                    out.put(_event("reply", item))
        except IntegrityError:  # the same client_message_id arrived twice at once
            session.rollback()
            out.put(_event("error", {"detail": "This message is already being answered.",
                                     "code": "busy"}))  # fmt: skip
        except Exception:
            logger.exception("assistant turn failed")
            session.rollback()
            out.put(_event("error", {"detail": "Something went wrong. Anything the assistant "
                                     "saved is listed in the conversation.",
                                     "code": "turn_failed"}))  # fmt: skip
        finally:
            chat = session.get(AgentSession, chat_id)
            if chat is not None:
                conversation.release(session, chat)
            out.put(None)


Starter = Callable[[Callable[[], None]], None]


def get_starter() -> Starter:
    """Starts a turn in its own thread. Tests replace it to run the turn in place."""
    return lambda work: threading.Thread(target=work, name="assistant-turn").start()


def _forward(out: "queue.Queue[bytes | None]") -> Iterator[bytes]:
    while True:
        try:
            item = out.get(timeout=PING_SECONDS)
        except queue.Empty:
            yield KEEPALIVE_COMMENT  # keeps proxies from closing a quiet connection
            continue
        if item is None:
            return
        yield item


# Returned directly (not a generator endpoint), so that 404 and 409 can still be sent before
# the stream starts.
@router.post(
    "/agent/sessions/{session_id}/stream",
    responses={200: {"content": {"text/event-stream": {}}, "description": "Server-Sent Events"}},
)
def stream_message(
    session_id: Id,
    body: StreamIn,
    db: DbSession,
    user_id: CurrentUserId,
    services: SearchServicesDep,
    llm: AgentLLM,
    opener: Annotated[Opener, Depends(get_session_opener)],
    start: Annotated[Starter, Depends(get_starter)],
) -> EventSourceResponse:
    """One turn as Server-Sent Events: a `step` event per tool call as it finishes, then one
    `reply` (the same as POST .../messages returns) or one `error`.

    A repeated `client_message_id` streams the stored reply (`replayed: true`) and runs
    nothing. Actions are committed as they happen, so a dropped connection loses none of them.
    """
    chat = _chat(db, user_id, session_id)
    if earlier := _replay(db, chat, body.client_message_id):
        return EventSourceResponse(iter([_event("reply", earlier)]), headers=SSE_HEADERS)
    _admit(db, user_id)
    if not conversation.claim(db, chat, datetime.now(UTC), TURN_SECONDS + 30):
        raise STILL_ANSWERING
    out: queue.Queue[bytes | None] = queue.Queue()
    start(lambda: _work(opener, chat.id, user_id, body, services, llm, out))
    return EventSourceResponse(_forward(out), headers=SSE_HEADERS)


def _replay(db: DbSession, chat: AgentSession, client_message_id: str) -> AgentReply | None:
    asked = db.scalar(
        select(AgentMessage).where(
            AgentMessage.session_id == chat.id,
            AgentMessage.client_message_id == client_message_id,
        )
    )
    if asked is None:
        return None
    later = db.scalars(
        select(AgentMessage)
        .where(AgentMessage.session_id == chat.id, AgentMessage.id > asked.id,
               AgentMessage.role == "assistant")
        .order_by(AgentMessage.id)
    )  # fmt: skip
    for row in later:
        data = row.tool_calls
        if isinstance(data, dict) and data.get("final"):
            return AgentReply.model_validate(
                {**data["reply"], "replayed": True, "message_id": row.id}
            )
    busy = chat.busy_until is not None and chat.busy_until > datetime.now(UTC)
    if busy:
        raise ApiError(409, "This message is still being answered. Try again shortly.", "busy")
    # The server stopped in the middle (a restart). Whatever it saved is in the history.
    raise ApiError(409, "This message was interrupted. Check the conversation, then send it "
                   "again.", "interrupted")  # fmt: skip


@router.get("/agent/sessions/{session_id}/messages")
def get_messages(session_id: Id, db: DbSession, user_id: CurrentUserId) -> list[StoredMessage]:
    _chat(db, user_id, session_id)
    rows = db.scalars(
        select(AgentMessage).where(AgentMessage.session_id == session_id).order_by(AgentMessage.id)
    )
    return [StoredMessage.model_validate(row, from_attributes=True) for row in rows]


@router.get("/memories")
def get_memories(db: DbSession, user_id: CurrentUserId) -> list[MemoryOut]:
    return [MemoryOut.model_validate(m, from_attributes=True) for m in list_memories(db, user_id)]


def _memory(db: DbSession, user_id: int, memory_id: int) -> AgentMemory:
    found = db.get(AgentMemory, memory_id)
    if found is None or found.user_id != user_id:
        raise ApiError(404, "Memory not found.", "not_found")
    return found


@router.put("/memories/{memory_id}")
def edit_memory(
    memory_id: Id, body: MemoryIn, db: DbSession, user_id: CurrentUserId,
    services: SearchServicesDep,
) -> MemoryOut:  # fmt: skip
    found = _memory(db, user_id, memory_id)
    found.content, found.kind = body.content, body.kind
    found.embedding = embed(services.embedder, body.content)  # retrieval follows the new words
    db.commit()
    return MemoryOut.model_validate(found, from_attributes=True)


@router.delete("/memories/{memory_id}", status_code=204)
def delete_memory(memory_id: Id, db: DbSession, user_id: CurrentUserId) -> None:
    db.delete(_memory(db, user_id, memory_id))
    db.commit()


@router.delete("/memories", status_code=204)
def delete_all_memories(db: DbSession, user_id: CurrentUserId) -> None:
    """Forget everything. Conversations keep their messages; delete those separately."""
    db.execute(delete(AgentMemory).where(AgentMemory.user_id == user_id))
    db.commit()
