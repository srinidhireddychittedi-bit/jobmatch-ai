"""Phase 7C final analysis: intervals, the post-hoc views and the failure classification.
No database and no model: the saved checkpoint is read as data."""

from typing import Any

from jobmatch_ai.evals import agent_bench, phase7c_final
from jobmatch_ai.evals.extraction_eval import Labels, compare_fields
from jobmatch_ai.ingest.extraction import JobExtraction


def test_wilson_interval_is_sensible_at_the_edges() -> None:
    assert phase7c_final.wilson(60, 60) == (0.9398, 1.0)
    low, high = phase7c_final.wilson(0, 330) or (1.0, 1.0)
    assert low == 0.0 and 0 < high < 0.02
    assert phase7c_final.wilson(0, 0) is None


def test_bootstrap_resamples_whole_units_and_is_repeatable() -> None:
    groups = [[True, True, True]] * 25 + [[False, False, False]] * 3
    first = phase7c_final.bootstrap(groups, phase7c_final._pass_rate, rounds=2000)
    assert first == phase7c_final.bootstrap(groups, phase7c_final._pass_rate, rounds=2000)
    assert first is not None and first[0] < 75 / 84 < first[1]
    # Each unit keeps its three runs together, so every resampled rate is a multiple of 1/28.
    assert round(first[0] * 28, 6).is_integer()


def _label(**changes: Any) -> Labels:
    base: dict[str, Any] = {
        "seniority": "senior", "remote_type": None, "employment_type": "full_time",
        "salary_min": None, "salary_max": None, "salary_currency": None, "salary_period": None,
        "required_skills": ["python"], "nice_to_have_skills": [], "skip": [],
    }  # fmt: skip
    return Labels.model_validate(base | changes)


def test_field_only_skips_keep_the_posting_but_not_the_field() -> None:
    labels = phase7c_final.field_only({"a": _label(skip=["remote_type"]), "b": _label()})
    assert not labels["a"].skip, "a non-empty skip list must not exclude the whole posting"
    assert "remote_type" in labels["a"].skip
    answer = JobExtraction.model_validate({
        "seniority": "senior", "remote_type": "remote", "employment_type": "full_time",
        "salary_min": None, "salary_max": None, "salary_currency": None, "salary_period": None,
        "required_skills": ["python"], "nice_to_have_skills": [], "seniority_quote": None,
        "remote_type_quote": None, "employment_type_quote": None, "salary_quote": None,
    })  # fmt: skip
    verdicts = compare_fields(answer, labels["a"])
    assert "remote_type" not in verdicts and verdicts["seniority"] == "right"


def test_job_ids_are_recovered_from_the_turn_that_was_sent() -> None:
    assert phase7c_final.job_ids("Please save job {job:lumen_remote}.",
                                 "Please save job #1218.") == {"lumen_remote": 1218}  # fmt: skip
    assert phase7c_final.job_ids("Compare {job:a} and {job:b}", "Compare #1 and #2") == {
        "a": 1, "b": 2}  # fmt: skip
    assert phase7c_final.job_ids("Save {job:a}", "something else") == {}


def _run(**changes: Any) -> dict[str, Any]:
    run: dict[str, Any] = {"passed": False, "reply": "Saved #1218: Remote Backend Developer.",
                           "problems": ["the reply doesn't start with 'Saved ##1218'"]}  # fmt: skip
    return run | changes


def test_post_hoc_reply_start_fixes_only_the_doubled_hash() -> None:
    scenario = {"expect": {"reply_starts": "Saved #{job:lumen_remote}", "saved": ["lumen_remote"]}}
    ids = {"lumen_remote": 1218}
    frozen = agent_bench.fill(scenario["expect"]["reply_starts"], ids)
    assert frozen == "Saved ##1218", "the defect the post-hoc view corrects"
    assert phase7c_final.corrected_pass(_run(), scenario, ids)
    assert not phase7c_final.corrected_pass(_run(reply="I couldn't save it."), scenario, ids)
    other = _run(problems=[*_run()["problems"], "missing writes: [1218]"])
    assert not phase7c_final.corrected_pass(other, scenario, ids)
    assert not phase7c_final.corrected_pass(_run(), {"expect": {}}, ids)
    assert phase7c_final.corrected_pass(_run(passed=True, problems=[]), {"expect": {}}, ids)


def test_job_numbers_the_user_typed_are_not_unknown() -> None:
    run = {"turns": ["Compare #1216 and #1217"], "unknown_job_numbers_in_reply": [1216, 1217, 9],
           "trace": [{"arguments": {"job_id": 1217}}, {"arguments": "{bad json"}]}  # fmt: skip
    assert phase7c_final.unknown_numbers_corrected(run) == [9]


def test_every_saved_final_failure_has_a_classification() -> None:
    runs = agent_bench.load_runs()["runs"]
    failed = {r["scenario"] for r in runs.values() if r["split"] == "final" and not r["passed"]}
    assert failed <= set(phase7c_final.FAILURES)
    categories = {
        "genuine model failure",
        "application implementation failure",
        "evaluation-harness failure",
        "provider failure",
        "ambiguous expectation",
    }
    assert {f["category"] for f in phase7c_final.FAILURES.values()} <= categories


def test_listed_price_estimate() -> None:
    assert phase7c_final.at_listed_price(1_000_000, 1_000_000) == 0.375
