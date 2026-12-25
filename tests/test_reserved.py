"""The reserved evaluation postings: shipped with the package, and extraction fails closed."""

import json
from contextlib import nullcontext
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

import jobmatch_ai.ingest.__main__ as cli
from jobmatch_ai.evals import backfill
from jobmatch_ai.ingest import reserved, sync
from jobmatch_ai.ingest.sync import SyncDeps, SyncOptions, backfill_extractions, sync_source
from tests.factories import make_raw
from tests.fakes import FakeConnector, FakeEmbedder, FakeLLM, extraction_json


def test_the_list_loads_by_package_path_from_any_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)  # no evals/ folder here, as in the production image
    assert len(reserved.load()) == 60


def test_the_list_copies_every_evaluation_set_it_names() -> None:
    sets = json.loads(reserved.RESERVED.read_text())["sets"]
    for item in sets:
        copied = json.loads(Path(item["copied_from"]).read_text())["postings"]
        assert set(copied) == set(item["keys"]), item["name"]
    assert backfill.held_out() == reserved.reserved_keys()
    assert set(json.loads(backfill.HOLDOUT_PATH.read_text())["postings"]) <= backfill.held_out()


def test_a_missing_or_empty_list_is_an_error_not_an_empty_set(tmp_path: Path) -> None:
    with pytest.raises(reserved.ReservedListError, match="can't read"):
        reserved.load(tmp_path / "missing.json")
    empty = tmp_path / "empty.json"
    empty.write_text('{"sets": [{"name": "x", "keys": []}]}')
    with pytest.raises(reserved.ReservedListError, match="empty"):
        reserved.load(empty)


def _queued(db: Session) -> FakeConnector:
    connector = FakeConnector("fake", [make_raw(external_id=f"r{i}",
                                                description_html=f"<p>posting {i}</p>")
                                       for i in range(3)])  # fmt: skip
    deps = SyncDeps(http=None, llm=None, embedder=FakeEmbedder())  # type: ignore[arg-type]
    sync_source(db, connector, deps, SyncOptions(force=True))  # stored, extraction queued
    return connector


def test_reserved_postings_never_reach_the_model(
    db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    _queued(db)
    monkeypatch.setattr(sync, "reserved_keys", lambda: frozenset({"fake:r1"}))
    llm = FakeLLM(default=extraction_json())

    totals = backfill_extractions(db, llm, 10)  # no do_not_extract given: the list still applies

    assert totals.extracted == 2
    assert not any("posting 1" in call[1]["content"] for call in llm.calls)


def test_extraction_stops_if_the_list_cant_be_read(
    db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    _queued(db)

    def unreadable() -> frozenset[str]:
        raise reserved.ReservedListError("can't read the reserved postings")

    monkeypatch.setattr(sync, "reserved_keys", unreadable)
    llm = FakeLLM(default=extraction_json())
    with pytest.raises(reserved.ReservedListError):
        backfill_extractions(db, llm, 10)
    assert llm.calls == []


@pytest.mark.parametrize("argv", [["extract"], ["sync"]])
def test_the_cli_refuses_to_extract_without_the_list(
    argv: list[str], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def unreadable() -> frozenset[str]:
        raise reserved.ReservedListError("can't read the reserved postings")

    monkeypatch.setattr(cli, "reserved_keys", unreadable)
    for name in ("get_engine", "sync_lock", "make_llm"):
        monkeypatch.setattr(cli, name, lambda *a, **k: pytest.fail("got past the check"))
    with pytest.raises(SystemExit) as exit_info:
        cli.main(argv)
    assert exit_info.value.code == 2
    assert "extraction refused" in capsys.readouterr().err


def test_a_sync_without_the_llm_doesnt_need_the_list(
    db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cli, "reserved_keys", lambda: pytest.fail("not needed without the LLM"))
    monkeypatch.setattr(cli, "Session", lambda engine: db)
    monkeypatch.setattr(cli, "get_engine", lambda: None)
    # run_sync takes its sources from enabled_connectors; patching all_connectors alone left
    # the real job boards in place, so the test fetched them over the network.
    monkeypatch.setattr(cli, "enabled_connectors", lambda names: [FakeConnector(jobs=[make_raw()])])
    monkeypatch.setattr(cli, "make_embedder", lambda settings: FakeEmbedder())
    monkeypatch.setattr(cli, "sync_lock", lambda engine: nullcontext(True))
    monkeypatch.setattr(cli, "flush_all", lambda: True)
    assert cli.main(["sync", "--no-llm"]) == 0
