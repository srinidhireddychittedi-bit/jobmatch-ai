"""Fills an empty, migrated database with synthetic data for a restore rehearsal.

  uv run python scripts/seed_synthetic.py postgresql+psycopg://jobmatch:jobmatch@127.0.0.1:5434/jobmatch

Jobs: the 24 made-up postings of the regression fixture, with their recorded 384-dimension
embeddings (evals/regression/), so the pgvector data is real model output, not random.
People: fictional accounts (@example.invalid) with profiles, saved jobs, impressions, a
conversation, memories, feedback and searches. Nothing here is real personal data.
Refuses a database that already has users, so it can't be pointed at a real one by mistake.
"""

import json
import sys
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from jobmatch_ai import accounts
from jobmatch_ai.db.models import (
    AgentMemory,
    AgentMessage,
    AgentSession,
    Feedback,
    IngestDeadLetter,
    IngestRun,
    Interaction,
    QueryLog,
    RecommendationImpression,
    Source,
    User,
)
from jobmatch_ai.db.session import make_engine
from jobmatch_ai.evals.regression import FIXTURES, LookupEmbedder, load_corpus
from jobmatch_ai.ingest.skills import sync_vocabulary
from jobmatch_ai.profile.models import CandidateProfile
from jobmatch_ai.profile.store import save_profile


def seed(url: str) -> dict[str, int]:
    fixture = json.loads(FIXTURES.read_text())
    embedder = LookupEmbedder()
    now = datetime.now(UTC)
    with Session(make_engine(url)) as session:
        if session.scalar(select(func.count()).select_from(User)):
            raise SystemExit("this database already has users; seed only an empty one")
        sync_vocabulary(session)
        ids = load_corpus(session, embedder, fixture)
        jobs = list(ids.values())
        password = accounts.hash_password("a fictional password")
        for n, item in enumerate(fixture["profiles"]):
            user = User(email=f"rehearsal-{item['id']}@example.invalid", password_hash=password)
            session.add(user)
            session.flush()
            save_profile(session, user.id, CandidateProfile.model_validate(item["profile"]),
                         embedder)  # fmt: skip
            for position, job_id in enumerate(jobs[n * 5 : n * 5 + 5], start=1):
                session.add(RecommendationImpression(user_id=user.id, job_id=job_id,
                                                     position=position, ranking="weighted",
                                                     personalised=False))  # fmt: skip
            session.add_all([
                Interaction(user_id=user.id, job_id=jobs[n * 5], type="save"),
                Interaction(user_id=user.id, job_id=jobs[n * 5 + 1], type="dismiss"),
                AgentMemory(user_id=user.id, kind="preference", content="Prefers remote work"),
                QueryLog(user_id=user.id, query="python remote", mode="hybrid",
                         result_ids=jobs[:3], latency_ms=42),
                Feedback(user_id=user.id, job_id=jobs[n * 5], rating=1, reason="good_fit"),
            ])  # fmt: skip
            chat = AgentSession(user_id=user.id, title="Synthetic conversation")
            session.add(chat)
            session.flush()
            session.add_all([
                AgentMessage(session_id=chat.id, role="user", content="Find me a remote job."),
                AgentMessage(session_id=chat.id, role="assistant", content="Here are three.",
                             model="scripted", input_tokens=120, output_tokens=30,
                             tool_calls={"final": True}),
            ])  # fmt: skip
        source_id = session.scalar(select(Source.id).limit(1))
        assert source_id is not None
        session.add_all([
            IngestRun(source_id=source_id, status="succeeded", started_at=now - timedelta(hours=1),
                      finished_at=now, fetched=24, new=24, embedded=24, stage="deduplicated"),
            IngestDeadLetter(source_id=source_id, task="store", external_id="broken-1",
                             content_hash="0" * 64, attempts=3, error="ValueError: synthetic",
                             first_failed_at=now, last_failed_at=now, dead_at=now),
        ])  # fmt: skip
        session.commit()
        return {"jobs": len(jobs), "users": len(fixture["profiles"])}


if __name__ == "__main__":
    print(json.dumps(seed(sys.argv[1])))
