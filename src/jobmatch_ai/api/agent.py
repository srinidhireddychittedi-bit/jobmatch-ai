"""The career assistant's conversations, and what it remembers. Logic: jobmatch_ai/agent/.

  POST   /me/agent/sessions                  start a conversation
  GET    /me/agent/sessions                  list them
  DELETE /me/agent/sessions/{id}             delete one with all its messages
  POST   /me/agent/sessions/{id}/messages    send a message, get the checked reply
  GET    /me/agent/sessions/{id}/messages    the stored messages and tool calls
  GET    /me/memories                        what the assistant remembers
  PUT    /me/memories/{id}                   correct a memory
  DELETE /me/memories/{id}, /me/memories     forget one, or everything

Like the profile, these belong to the one local user until sign-in exists (phase 6A), and
don't exist in production. A conversation or memory of another user answers 404, the same as
one that doesn't exist, so ids can't be probed.
"""

from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, HTTPException, Path
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from jobmatch_ai.agent import conversation
from jobmatch_ai.agent.loop import MAX_MESSAGE_CHARS, TURN_SECONDS, AgentReply, run_turn
from jobmatch_ai.agent.memory import embed, list_memories
from jobmatch_ai.api.deps import AgentLLM, CurrentUserId, DbSession, SearchServicesDep
from jobmatch_ai.db.models import AgentMemory, AgentMessage, AgentSession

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


def _chat(db: DbSession, user_id: int, session_id: int) -> AgentSession:
    found = db.get(AgentSession, session_id)
    if found is None or found.user_id != user_id:
        raise HTTPException(404, "Conversation not found.")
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
    now = datetime.now(UTC)
    if not conversation.claim(db, chat, now, TURN_SECONDS + 30):
        raise HTTPException(409, "The assistant is still answering the previous message.")
    try:
        return run_turn(
            db, chat.id, user_id, body.message, services, llm,
            user_row_values={"client_message_id": body.client_message_id},
        )  # fmt: skip
    except IntegrityError:  # the same client_message_id arrived twice at once
        db.rollback()
        raise HTTPException(409, "This message is already being answered.") from None
    finally:
        conversation.release(db, chat)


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
            return AgentReply.model_validate({**data["reply"], "replayed": True})
    raise HTTPException(409, "This message is already being answered.")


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
        raise HTTPException(404, "Memory not found.")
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
