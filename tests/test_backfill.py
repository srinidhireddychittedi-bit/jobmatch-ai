"""The daily backfill: its allowance, its choice of postings, and stopping and resuming.

The LLM is a fake and nothing waits.
"""

import json
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from jobmatch_ai.db.models import AgentMessage, AgentSession, ExtractionCache, Job
from jobmatch_ai.evals import backfill
from jobmatch_ai.evals.backfill import allowance, balanced, recent_use, run_batch
from jobmatch_ai.ingest import sync
from jobmatch_ai.ingest.sync import backfill_extractions, sync_source
from jobmatch_ai.llm.base import LLMUnavailableError
from tests.factories import make_raw, make_user
from tests.fakes import FakeConnector, FakeLLM, extraction_json
from tests.test_sync import FORCE, make_deps


class CountingLLM(FakeLLM):
    """A FakeLLM with the two things a batch reads from the real client."""

    def __init__(self, *args: Any, requests_left: int = 100, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._start = requests_left

    @property
    def http(self) -> list[Any]:
        return list(self.calls)

    @property
    def requests_left(self) -> int:
        return self._start - len(self.calls)


@pytest.fixture
def plan(db: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Four stored postings; three are planned and one is reserved."""
    names = ["a", "b", "c", "secret"]
    jobs = [make_raw(external_id=n, company_name=n, title=f"Engineer {n}") for n in names]
    sync_source(db, FakeConnector(jobs=jobs), make_deps(), FORCE)
    keys = [f"fake:{n}" for n in names]
    monkeypatch.setattr(backfill, "PLAN_PATH", tmp_path / "plan.json")
    monkeypatch.setattr(backfill, "HOLDOUT_PATH", tmp_path / "holdout.json")
    monkeypatch.setattr("time.sleep", lambda seconds: None)
    backfill.PLAN_PATH.write_text(json.dumps({"postings": keys}))
    backfill.HOLDOUT_PATH.write_text(json.dumps({"postings": ["fake:secret"]}))
    reserved = frozenset({"fake:secret"})  # stands in for the package's reserved list
    monkeypatch.setattr(backfill, "reserved_keys", lambda: reserved)
    monkeypatch.setattr(sync, "reserved_keys", lambda: reserved)
    return keys


def extracted(db: Session) -> set[str]:
    return set(db.scalars(select(Job.external_id).where(Job.extraction_hash.is_not(None))))


def test_allowance_keeps_the_reserve() -> None:
    assert allowance(requests=0, tokens=0) == 45
    assert allowance(requests=50, tokens=0) == 20  # 100 - 30 reserved - 50 used
    assert allowance(requests=0, tokens=113_600) == 10  # (200,000 - 60,000 - 113,600) / 2,630
    assert allowance(requests=90, tokens=0) == 0
    assert allowance(requests=0, tokens=190_000) == 0


def test_balanced_choice_includes_small_groups() -> None:
    candidates = {f"en{i}": {"language": "English"} for i in range(95)}
    candidates |= {f"nl{i}": {"language": "Dutch"} for i in range(5)}

    chosen = balanced(candidates, 20, seed=1)

    assert len(set(chosen)) == 20
    assert sum(key.startswith("nl") for key in chosen) == 1
    assert chosen == balanced(candidates, 20, seed=1)


def test_batches_resume_and_never_repeat_a_posting(db: Session, plan: list[str]) -> None:
    llm = CountingLLM(default=extraction_json())

    first = run_batch(db, llm, 2)
    assert extracted(db) == {"a", "b"}
    assert first["totals"]["postings_left_in_plan"] == 1

    run_batch(db, llm, 10)
    run_batch(db, llm, 10)  # nothing left

    assert extracted(db) == {"a", "b", "c"}  # never the reserved posting
    assert len(llm.calls) == 3
    assert recent_use(db) == (3, 360)


def test_a_repeated_text_comes_from_the_cache(db: Session, plan: list[str]) -> None:
    llm = CountingLLM(default=extraction_json())
    run_batch(db, llm, 1)
    db.query(Job).update({Job.extraction_hash: None})

    report = run_batch(db, llm, 1)

    assert report["totals"]["from_cache"] == 1
    assert len(llm.calls) == 1
    assert len(db.scalars(select(ExtractionCache)).all()) == 1


def test_a_batch_stops_at_the_reserved_requests(db: Session, plan: list[str]) -> None:
    llm = CountingLLM(default=extraction_json(), requests_left=31)

    report = run_batch(db, llm, 3)

    assert report["stopped_because"] == "only the reserved requests are left"
    assert extracted(db) == {"a"}


def test_an_outage_ends_the_batch_and_keeps_finished_work(db: Session, plan: list[str]) -> None:
    llm = CountingLLM([extraction_json(), LLMUnavailableError("429")], default=extraction_json())

    report = run_batch(db, llm, 3)

    assert report["totals"] | {"extracted": 1, "failed": 1} == report["totals"]
    assert extracted(db) == {"a"}
    run_batch(db, llm, 3)
    assert extracted(db) == {"a", "b", "c"}


def test_the_general_extract_command_leaves_reserved_postings_out(
    db: Session, plan: list[str]
) -> None:
    llm = FakeLLM(default=extraction_json())
    backfill_extractions(db, llm, 50)  # the reserved list applies without being passed
    assert extracted(db) == {"a", "b", "c"}


def test_the_assistants_model_calls_count_against_the_allowance(db: Session) -> None:
    chat = AgentSession(user_id=make_user(db).id)
    db.add(chat)
    db.flush()
    db.add_all(
        [
            AgentMessage(session_id=chat.id, role="user", content="hi"),
            AgentMessage(session_id=chat.id, role="assistant", input_tokens=900, output_tokens=100),
        ]
    )
    db.flush()

    assert recent_use(db) == (1, 1000)
