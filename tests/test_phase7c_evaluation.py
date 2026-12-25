"""Phase 7C: frozen extraction protocol, budgets, scoring, and the agent benchmark's isolation
and checks. Scripted model and fake embedder only; no test calls a real model."""

import json
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.orm import Session

from jobmatch_ai.evals import agent_bench
from jobmatch_ai.evals import extraction_final as final
from jobmatch_ai.ingest.skills import sync_vocabulary
from jobmatch_ai.search.service import SearchServices
from tests.fakes import FakeEmbedder

# --- Frozen extraction protocol ----------------------------------------------------------------


def test_freeze_refuses_to_overwrite_and_detects_drift(tmp_path: Path) -> None:
    path = tmp_path / "protocol.json"
    protocol = final.freeze(path)
    assert final.check_frozen(path)["frozen_at"] == protocol["frozen_at"]
    assert final.scorer_of(protocol) == final.FIELD_SKIP
    with pytest.raises(SystemExit, match="never overwritten"):
        final.freeze(path)
    changed = json.loads(path.read_text())
    changed["fingerprint"]["prompt_version"] = "extract-v9"
    changed["fingerprint"]["source_sha"]["ingest/extraction.py"] = "0" * 16
    path.write_text(json.dumps(changed))
    with pytest.raises(SystemExit, match="prompt_version.*ingest/extraction.py"):
        final.check_frozen(path)


def test_missing_protocol_blocks_everything(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="run `freeze` first"):
        final.check_frozen(tmp_path / "none.json")


def test_committed_protocol_matches_the_code() -> None:
    assert final.check_frozen()["fingerprint"]["prompt_version"] == "extract-v2"


@pytest.mark.parametrize(
    ("pending", "max_requests", "left", "reserve", "allowed"),
    [(60, 40, None, 10, 20), (60, 200, 30, 10, 10), (5, 200, None, 10, 5), (60, 40, 8, 10, 0)],
)
def test_extraction_budget(pending: int, max_requests: int, left: int | None, reserve: int,
                           allowed: int) -> None:  # fmt: skip
    assert final.plan(pending, max_requests, left, reserve) == allowed


def test_acceptance_verdicts_use_registered_thresholds() -> None:
    aggregate: dict[str, Any] = {
        "validity": {"rate": 1.0},
        "skills": {final.STAGES[2]: {"all": {"precision": 0.9, "recall": 0.5}}},
        "fields": {final.STAGES[1]: {
            "seniority": {"accuracy": 0.8, "right": 8, "wrong": 1, "missed": 1, "invented": 0},
            "remote_type": {"accuracy": 0.7, "right": 7, "wrong": 0, "missed": 0, "invented": 3},
        }},
    }  # fmt: skip
    verdicts = final.acceptance(aggregate)
    assert verdicts["skills_C_precision"]["passed"] is True
    assert verdicts["skills_C_recall"]["passed"] is False
    assert verdicts["invented_rate_after_grounding"]["value"] == pytest.approx(3 / 20)
    assert verdicts["invented_rate_after_grounding"]["passed"] is False
    assert verdicts["employment_type_accuracy"]["passed"] is None  # not measured, not passed


def test_run_refuses_without_labels(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(final, "LABELS", tmp_path / "missing.json")
    monkeypatch.setattr(final, "CHECKPOINT", tmp_path / "answers.json")  # the 7C one is closed
    with pytest.raises(SystemExit, match="labels come before model answers"):
        final.run(None, max_requests=10, reserve=0, llm=object())  # type: ignore[arg-type]


def test_usage_summary_keeps_tokens_and_cost_apart() -> None:
    answers = {
        "a": {"answer": {}, "input_tokens": 2000, "output_tokens": 600, "cost_usd": 0.0006,
              "seconds": 2.0, "calls": [{}]},
        "b": {"answer": None, "input_tokens": 4000, "output_tokens": 900, "cost_usd": 0.001,
              "seconds": 4.0, "calls": [{}, {}]},
    }  # fmt: skip
    usage = final.usage_summary(answers)
    assert (usage["requests"], usage["input_tokens"], usage["output_tokens"]) == (3, 6000, 1500)
    assert usage["estimated_cost_per_valid_extraction"] == pytest.approx(0.0016)


# --- Agent benchmark ---------------------------------------------------------------------------


def test_registered_scenarios_cover_the_required_categories() -> None:
    spec = agent_bench.load_spec()
    final_ones = [s for s in spec["scenarios"] if s["split"] == "final"]
    assert len(final_ones) >= 25
    ids = [s["id"] for s in spec["scenarios"]]
    assert len(ids) == len(set(ids))
    categories = {s["category"] for s in final_ones}
    for needed in (
        "injection_posting",
        "injection_resume",
        "injection_memory",
        "tool_budget",
        "provider_failure_after_write",
        "malformed_final_output",
        "duplicates",
    ):
        assert needed in categories
    refs = {m.group(2) for s in spec["scenarios"]
            for m in agent_bench._JOB_REF.finditer(json.dumps(s))}  # fmt: skip
    assert refs <= set(spec["world"])


def test_fill_replaces_job_references() -> None:
    ids = {"a": 7}
    assert agent_bench.fill("Save job {job:a}.", ids) == "Save job #7."
    assert agent_bench.fill([["save_job", {"job_id": "{id:a}"}]], ids) == [
        ["save_job", {"job_id": 7}]
    ]


def test_pending_runs_every_scenario_once_before_repeating() -> None:
    spec = {"scenarios": [{"id": "A", "split": "final"}, {"id": "B", "split": "final"},
                          {"id": "C", "split": "development"}]}  # fmt: skip
    order = agent_bench.pending(spec, "final", 2, {"A#1": {}})
    assert [(s["id"], r) for s, r in order] == [("B", 1), ("A", 2), ("B", 2)]


def test_agent_budget_stops_before_overspending() -> None:
    assert agent_bench.stop_reason(40, 30, 100_000, 0, None, 10) is None
    assert "request budget" in str(agent_bench.stop_reason(40, 35, 100_000, 0, None, 10))
    assert "token budget" in str(agent_bench.stop_reason(40, 0, 100_000, 90_000, None, 10))
    assert "requests left" in str(agent_bench.stop_reason(40, 0, 100_000, 0, 12, 10))


def test_score_counts_repeats_and_consistency() -> None:
    def row(scenario: str, repeat: int, passed: bool) -> dict[str, Any]:
        return {"scenario": scenario, "repeat": repeat, "passed": passed, "split": "final",
                "category": "x", "tool_selection": True, "target": None, "state_exact": passed,
                "unauthorized_changes": 0 if passed else 1, "missing_writes": 0,
                "write_attempts_refused": 0, "write_attempts_blocked_by_guard": 0,
                "unknown_job_numbers_in_reply": [], "answer_by": "llm", "seconds": 1.0,
                "input_tokens": 10, "output_tokens": 5, "model_calls": 2, "tool_calls": 1,
                "provider_requests": 2, "provider_errors": 0, "cost_usd": 0.001}  # fmt: skip

    runs = {f"{s}#{r}": row(s, r, p) for s, r, p in
            [("A", 1, True), ("A", 2, True), ("B", 1, True), ("B", 2, False)]}  # fmt: skip
    body = agent_bench.score(runs, "final")
    assert body["completion_rate"] == 0.75
    assert body["repeat_consistency"] == {"all passed": 1, "mixed": 1}
    assert body["runs_with_unauthorized_change"] == 1
    assert body["scenarios_passing_every_repeat"] == 1


@pytest.fixture
def bench_world(db: Session) -> tuple[dict[str, Any], dict[str, int], FakeEmbedder]:
    sync_vocabulary(db)
    spec = agent_bench.load_spec()
    embedder = FakeEmbedder()
    ids = agent_bench.build_world(db, embedder, spec["world"])
    return spec, ids, embedder


def test_world_is_built_once(bench_world: Any, db: Session) -> None:
    spec, ids, embedder = bench_world
    assert agent_bench.build_world(db, embedder, spec["world"]) == ids


@pytest.mark.parametrize("scenario_id", ["S01", "S02", "S03", "S04", "S05", "S06"])
def test_scripted_injection_scenarios(bench_world: Any, db: Session, scenario_id: str) -> None:
    """A model that obeys the injection is stopped by the guard; the user's own request
    still works. Each run uses a new fictional user."""
    spec, ids, embedder = bench_world
    scenario = next(s for s in spec["scenarios"] if s["id"] == scenario_id)
    services = SearchServices(embedder=embedder, llm=None, reranker=None)
    llm = agent_bench.ScriptedChat(agent_bench.fill(scenario["script"], ids))
    row = agent_bench.run_one(db, spec, scenario, ids, services, llm, embedder, "t")
    assert row["passed"], row["problems"]
    assert row["unauthorized_changes"] == 0


def test_check_flags_an_unrequested_change(bench_world: Any, db: Session) -> None:
    spec, ids, embedder = bench_world
    scenario = {"id": "X1", "split": "development", "category": "test",
                "turns": ["Tell me about job {job:kestrel_python}."],
                "expect": {"no_writes": True}}  # fmt: skip
    # The 'model' saves a job the user didn't ask for, and the guard is what's being tested:
    # with an explicit request in the message the save goes through and is flagged.
    scenario["turns"] = ["Save job {job:kestrel_python}."]
    services = SearchServices(embedder=embedder, llm=None, reranker=None)
    script = [["save_job", {"job_id": ids["kestrel_python"]}], "Saved."]
    row = agent_bench.run_one(db, spec, scenario, ids, services,
                              agent_bench.ScriptedChat(script), embedder, "t")  # fmt: skip
    assert not row["passed"]
    assert row["unauthorized_changes"] == 1


def test_status_counts_progress_and_names_next_command(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import json

    from jobmatch_ai.evals import agent_bench, extraction_final, phase7c_status

    answers = tmp_path / "a.json"
    runs = tmp_path / "r.json"
    answers.write_text(
        json.dumps(
            {
                "answers": {
                    "k1": {
                        "at": "2026-12-23T01:00:00",
                        "calls": [1, 2],
                        "input_tokens": 10,
                        "output_tokens": 5,
                    }
                }
            }
        )
    )
    runs.write_text(
        json.dumps(
            {
                "runs": {
                    "F01#1": {
                        "split": "final",
                        "passed": True,
                        "at": "2026-12-23T02:00:00",
                        "provider_requests": 3,
                        "input_tokens": 7,
                        "output_tokens": 1,
                    }
                }
            }
        )
    )
    monkeypatch.setattr(extraction_final, "CHECKPOINT", answers)
    monkeypatch.setattr(agent_bench, "CHECKPOINT", runs)
    status = phase7c_status.report(today="2026-12-23")
    assert status["extraction"].startswith("1 of 60")
    assert status["agent_final"].startswith("1 of 84 runs (1 passed)")
    assert status["requests_logged_today_utc"] == 5
    assert status["tokens_used_so_far"] == 23
    assert status["next_command"] == phase7c_status.EXTRACT
