"""Golden tests: the Phase 7C confirmatory results must stay reproducible as the code changes.

No database and no model: they read the saved checkpoints and results. Rescoring the extraction
needs the 60 postings in the development database, so that part is checked by
`python -m jobmatch_ai.evals.phase7c_final verify` instead (docs/fix-plan-7c.md, item 8).
If one of these fails after a change, the change altered how the 7C results are computed:
add a new version beside the old one instead of editing the old one or these numbers.
"""

import hashlib
import json
from functools import cache
from pathlib import Path
from typing import Any

import pytest

from jobmatch_ai.evals import agent_bench, phase7c_final, results
from jobmatch_ai.evals import extraction_final as final


@cache
def saved(name: str) -> dict[str, Any]:
    result: dict[str, Any] = json.loads(phase7c_final.SAVED[name].read_text())
    return result


def test_the_agent_runs_still_score_75_of_84_with_the_frozen_checks() -> None:
    runs = agent_bench.load_runs()["runs"]
    official = agent_bench.score(runs, "final")
    assert official == saved("agent")["official"]
    assert (official["runs"], round(official["completion_rate"] * 84)) == (84, 75)
    assert official["scenarios_passing_every_repeat"] == 25
    assert agent_bench.unknown_job_number_runs(runs, "final") == {"v1": 3, "v2": 0}


def test_the_whole_agent_analysis_reproduces_including_the_post_hoc_view() -> None:
    fresh = phase7c_final.agent_report()
    assert phase7c_final.differences(fresh, saved("agent")) == []
    assert fresh["posthoc_reply_start"]["passed"] == 81


def test_the_fixed_template_matches_what_f23_and_f24_replied() -> None:
    spec = {s["id"]: s for s in agent_bench.load_spec()["scenarios"]}
    runs = agent_bench.load_runs()["runs"]
    for sid in ("F23", "F24"):
        for repeat in (1, 2, 3):
            run = runs[f"{sid}#{repeat}"]
            ids = phase7c_final.job_ids(spec[sid]["turns"][0], run["turns"][0])
            expected = agent_bench.fill(spec[sid]["expect"]["reply_starts"], ids)
            assert run["reply"].startswith(expected), (sid, repeat, expected)
            assert not run["passed"], "the saved verdict stays as it was"


def test_the_saved_extraction_inputs_are_the_ones_that_were_scored() -> None:
    analysis = saved("extraction")
    checkpoint = final.CHECKPOINT.read_bytes()
    assert hashlib.sha256(checkpoint).hexdigest() == analysis["inputs"]["checkpoint_sha256"]
    assert final._sha(final.LABELS.read_bytes()) in analysis["inputs"]["labels"]
    assert len(final.load_checkpoint()["answers"]) == 60
    assert final.scorer_of(json.loads(final.PROTOCOL.read_text())) == final.POSTING_SKIP


def test_the_official_extraction_numbers_and_verdicts() -> None:
    official = json.loads(phase7c_final.OFFICIAL_EXTRACTION.read_text())["aggregate"]
    analysis = saved("extraction")
    assert analysis["official"]["aggregate"] == official
    assert analysis["official"]["postings_scored"] == 33
    assert analysis["posthoc_field_skips"]["postings_scored"] == 60
    skills = official["skills"]["C: after vocabulary"]["all"]
    assert (round(skills["precision"], 3), round(skills["recall"], 3)) == (0.867, 0.788)
    assert final.acceptance(official) == official["acceptance"]
    assert all(rule["passed"] for rule in official["acceptance"].values())


def test_the_closed_checkpoints_are_the_saved_7c_files() -> None:
    shas = {hashlib.sha256(path.read_bytes()).hexdigest()
            for path in (agent_bench.CHECKPOINT, final.CHECKPOINT)}  # fmt: skip
    assert shas == set(results.CLOSED_CHECKPOINTS)


def _copy(source: Path, tmp_path: Path) -> Path:
    copy = tmp_path / "renamed.json"
    copy.write_bytes(source.read_bytes())
    return copy


def _never(*args: Any, **kwargs: Any) -> Any:
    raise AssertionError("got past the closed-checkpoint check")


def test_an_agent_run_refuses_the_7c_runs_before_doing_anything(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = agent_bench.CHECKPOINT.read_bytes()
    copy = _copy(agent_bench.CHECKPOINT, tmp_path)
    monkeypatch.setattr(agent_bench, "load_spec", _never)
    with pytest.raises(SystemExit, match="never written again"):
        agent_bench.run_split("final", repeats=5, max_requests=1, max_tokens=1, reserve=0,
                              llm=object(), checkpoint=copy)  # fmt: skip
    with pytest.raises(SystemExit, match="Phase 7C agent"):
        agent_bench.save_runs({"runs": {}, "sessions": []}, copy)
    assert copy.read_bytes() == original
    fresh = tmp_path / "rerun.json"
    agent_bench.save_runs({"runs": {}, "sessions": []}, fresh)
    assert agent_bench.load_runs(fresh) == {"runs": {}, "sessions": []}


def test_an_extraction_run_refuses_the_7c_answers_before_doing_anything(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = final.CHECKPOINT.read_bytes()
    copy = _copy(final.CHECKPOINT, tmp_path)
    monkeypatch.setattr(final, "CHECKPOINT", copy)
    monkeypatch.setattr(final, "check_frozen", _never)
    with pytest.raises(SystemExit, match="never written again"):
        final.run(None, max_requests=1, reserve=0, llm=object())  # type: ignore[arg-type]
    with pytest.raises(SystemExit, match="Phase 7C extraction"):
        final.write_checkpoint({"answers": {}, "sessions": []}, copy)
    assert copy.read_bytes() == original
