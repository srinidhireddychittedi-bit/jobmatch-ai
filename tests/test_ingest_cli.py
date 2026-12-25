"""Regression tests for problems found in the original project's first real ingestion run."""

from contextlib import nullcontext
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

import jobmatch_ai.ingest.__main__ as cli
from jobmatch_ai.db.models import IngestRun
from jobmatch_ai.ingest.sync import SyncDeps, SyncOptions, backfill_extractions, sync_source
from jobmatch_ai.llm.groq_client import GroqClient
from tests.factories import make_raw
from tests.fakes import FakeConnector, FakeEmbedder, FakeLLM, extraction_json


def test_sync_command_exit_code_after_session_closes(
    db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    # That run crashed computing the exit code: it read IngestRun objects
    # after the session had closed (DetachedInstanceError).
    monkeypatch.setattr(cli, "Session", lambda engine: db)  # main() closes it, like production
    monkeypatch.setattr(cli, "get_engine", lambda: None)
    # run_sync takes its sources from enabled_connectors; patching all_connectors alone left
    # the real job boards in place, so the test fetched them over the network.
    monkeypatch.setattr(cli, "enabled_connectors", lambda names: [FakeConnector(jobs=[make_raw()])])
    monkeypatch.setattr(cli, "make_embedder", lambda settings: FakeEmbedder())
    monkeypatch.setattr(cli, "sync_lock", lambda engine: nullcontext(True))
    monkeypatch.setattr(cli, "flush_all", lambda: True)

    assert cli.main(["sync", "--no-llm"]) == 0


def test_backfill_extracts_queued_jobs_without_fetching(db: Session) -> None:
    source = FakeConnector(jobs=[make_raw(description_html=f"<p>{i}</p>") for i in range(3)])
    deps = SyncDeps(http=None, llm=None, embedder=FakeEmbedder())  # type: ignore[arg-type]
    sync_source(db, source, deps, SyncOptions(force=True))  # no LLM: 3 jobs queued
    runs_before = db.scalar(select(func.count()).select_from(IngestRun))

    totals = backfill_extractions(db, FakeLLM(default=extraction_json()), max_per_source=10)

    assert (totals.extracted, totals.failed) == (3, 0)
    assert source.fetch_count == 1  # the backfill didn't call the source
    assert db.scalar(select(func.count()).select_from(IngestRun)) == runs_before  # no fake "sync"


def test_groq_client_sends_reasoning_effort_and_strict_schema() -> None:
    sent: dict[str, Any] = {}

    def create(**kwargs: Any) -> Any:
        sent.update(kwargs)
        message = SimpleNamespace(content="{}")
        return SimpleNamespace(
            choices=[SimpleNamespace(message=message)],
            usage=SimpleNamespace(prompt_tokens=1, completion_tokens=2),
            model="m",
        )

    client = GroqClient(api_key="test", model="m", reasoning_effort="low")
    client._client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=create))
    )  # type: ignore[assignment]

    client.complete([{"role": "user", "content": "hi"}], json_schema={"type": "object"})

    assert sent["reasoning_effort"] == "low"
    assert sent["response_format"]["json_schema"]["strict"] is True
    assert sent["temperature"] == 0


def test_backfill_respects_source_and_token_budget(db: Session) -> None:
    deps = SyncDeps(http=None, llm=None, embedder=FakeEmbedder())  # type: ignore[arg-type]
    for name in ("one", "two"):
        jobs = [make_raw(description_html=f"<p>{name} {i}</p>") for i in range(5)]
        sync_source(db, FakeConnector(name, jobs), deps, SyncOptions(force=True))
    llm = FakeLLM(default=extraction_json())  # 120 tokens per call

    totals = backfill_extractions(db, llm, 10, sources=["two"], token_budget=240)

    assert (totals.extracted, totals.input_tokens + totals.output_tokens) == (2, 240)
    assert all('"two ' in call[1]["content"] for call in llm.calls)
