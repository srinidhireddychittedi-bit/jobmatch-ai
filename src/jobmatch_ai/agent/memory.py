"""Long-term memory: short things the user asked the assistant to keep.

  kind="preference"  "I prefer small companies"
  kind="fact"        "I'm moving to Lisbon in March"

The text is always a quote of the user's own message (guard.py), never the model's summary
of it, so a memory can't contain something the user didn't say. It is still treated as data:
it goes into the prompt as context and can never authorise an action.

Preferences that should change results (remote, places, salary, excluded words) are saved in
the profile by `update_preferences`; a memory alone would only be text the model may ignore.

Retrieval: every preference is relevant to every request, so the newest ones always go in.
Facts are chosen by meaning: the ones whose embedding is closest to the user's message.
Every query filters on the user's id first, so one user's memories can't reach another.
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from jobmatch_ai.db.models import AgentMemory
from jobmatch_ai.llm.embeddings import Embedder

MAX_MEMORIES = 200  # per user
PREFERENCES_IN_PROMPT = 5
FACTS_IN_PROMPT = 3


class MemoryFullError(Exception):
    pass


def _same_text(text: str) -> str:
    return " ".join(text.casefold().split()).rstrip(".!")


def remember(
    session: Session, user_id: int, kind: str, content: str, embedder: Embedder
) -> AgentMemory:
    """Save a memory, or refresh an identical one.

    Only identical text counts as a duplicate. Embeddings can't decide it: on 2026-12-21,
    "I have a work visa for Germany" and "... for France" were more similar (0.89) than
    "No fintech companies" and "I don't want to work in fintech" (0.75)
    (experiments/memory_similarity.py).
    """
    mine = list(session.scalars(select(AgentMemory).where(AgentMemory.user_id == user_id)))
    for memory in mine:
        if memory.kind == kind and _same_text(memory.content) == _same_text(content):
            memory.last_used_at = func.now()
            session.flush()
            return memory
    if len(mine) >= MAX_MEMORIES:
        raise MemoryFullError
    memory = AgentMemory(
        user_id=user_id, kind=kind, content=content, embedding=embed(embedder, content)
    )
    session.add(memory)
    session.flush()
    return memory


def embed(embedder: Embedder, text: str) -> list[float] | None:
    try:
        return embedder.embed_documents([text])[0]
    except Exception:  # without a vector the memory is still kept, and found by recency
        return None


def relevant(session: Session, user_id: int, query_vector: list[float] | None) -> list[AgentMemory]:
    """The newest preferences, then the facts closest to the message (newest without a vector)."""
    preferences = list(
        session.scalars(
            select(AgentMemory)
            .where(AgentMemory.user_id == user_id, AgentMemory.kind == "preference")
            .order_by(AgentMemory.id.desc())
            .limit(PREFERENCES_IN_PROMPT)
        )
    )
    facts = select(AgentMemory).where(AgentMemory.user_id == user_id, AgentMemory.kind == "fact")
    if query_vector is not None:
        distance = AgentMemory.embedding.cosine_distance(query_vector)
        facts = facts.order_by(distance.asc().nulls_last(), AgentMemory.id.desc())
    else:
        facts = facts.order_by(AgentMemory.id.desc())
    return preferences + list(session.scalars(facts.limit(FACTS_IN_PROMPT)))


def list_memories(session: Session, user_id: int) -> list[AgentMemory]:
    return list(
        session.scalars(
            select(AgentMemory)
            .where(AgentMemory.user_id == user_id)
            .order_by(AgentMemory.kind, AgentMemory.id)
        )
    )
