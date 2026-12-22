"""The extraction pilot's scoring and review import. No network, no LLM."""

import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError
from sqlalchemy.orm import Session

from jobmatch_ai.evals import extraction_eval
from jobmatch_ai.evals.extraction_eval import (
    Labels,
    compare_fields,
    import_review,
    label_differences,
    language,
    states_pay,
)
from jobmatch_ai.evals.metrics import f1
from jobmatch_ai.ingest.extraction import JobExtraction
from jobmatch_ai.ingest.skills import SkillMatcher, sync_vocabulary
from tests.fakes import extraction_json

EMPTY: dict[str, Any] = {
    "seniority": None, "remote_type": None, "employment_type": None, "salary_min": None,
    "salary_max": None, "salary_currency": None, "salary_period": None,
    "required_skills": [], "nice_to_have_skills": [],
}  # fmt: skip


def test_fields_are_right_wrong_missed_or_invented() -> None:
    got = JobExtraction.model_validate(
        extraction_json(seniority="senior", remote_type="remote", employment_type=None)
    )
    want = Labels(
        **{**EMPTY, "seniority": "lead", "employment_type": "contract", "skip": ["salary_min"]}
    )

    verdicts = compare_fields(got, want)

    assert verdicts["seniority"] == "wrong"
    assert verdicts["remote_type"] == "invented"
    assert verdicts["employment_type"] == "missed"
    assert "salary_min" not in verdicts


def test_language_of_a_posting() -> None:
    assert language("Wir suchen dich für die Arbeit mit der neuen Software") == "German"
    assert language("We are looking for an engineer to work with the team") == "English"


def test_pay_needs_an_amount_and_a_currency() -> None:
    assert states_pay("Salary: €60,000 - €75,000 per year")
    assert not states_pay("A competitive salary, 25 days of holiday")


def test_review_import_keeps_earlier_reviews(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(extraction_eval, "HUMAN_LABELS", tmp_path / "human.json")
    download = tmp_path / "download.json"
    for key in ("a:1", "a:2"):
        download.write_text(json.dumps({"labels": {key: EMPTY}}))
        assert import_review(download, {"a:1", "a:2"}) == 1

    saved = json.loads((tmp_path / "human.json").read_text())
    assert list(saved["labels"]) == ["a:1", "a:2"]
    assert saved["labels_by"] == "human"


def test_review_import_rejects_unknown_postings_and_fields(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(extraction_eval, "HUMAN_LABELS", tmp_path / "human.json")
    download = tmp_path / "download.json"
    download.write_text(json.dumps({"labels": {"a:9": EMPTY}}))
    with pytest.raises(SystemExit):
        import_review(download, {"a:1"})
    download.write_text(json.dumps({"labels": {"a:1": {**EMPTY, "extra": 1}}}))
    with pytest.raises(ValidationError):
        import_review(download, {"a:1"})
    assert not (tmp_path / "human.json").exists()


def test_label_differences_between_two_labellers(db: Session) -> None:
    sync_vocabulary(db)
    first = {"a:1": Labels(**{**EMPTY, "seniority": "lead", "required_skills": ["k8s", "python"]})}
    second = {
        "a:1": Labels(**{**EMPTY, "required_skills": ["Kubernetes"], "skip": ["remote_type"]})
    }

    result = label_differences(SkillMatcher(db), first, second)

    assert result["agreement"]["seniority"] == [0, 1]
    assert result["agreement"]["remote_type"] == [0, 0]  # ambiguous, so not compared
    assert result["differences"] == [
        {"key": "a:1", "what": "required_skills", "first": "python", "second": "-"},
        {"key": "a:1", "what": "seniority", "first": "lead", "second": None},
    ]


def test_f1_is_the_harmonic_mean() -> None:
    assert f1(0.5, 1.0) == pytest.approx(2 / 3)
    assert f1(0.0, 0.0) == 0.0
    assert f1(None, 1.0) is None


def test_automated_labels_have_evidence_and_are_not_called_human() -> None:
    content = json.loads(extraction_eval.AUTOMATED_LABELS.read_text())

    assert content["labels_by"] == "automated_review"
    assert content["human_reviewed"] is False
    assert len(content["labels"]) == extraction_eval.REVIEW_SIZE
    for key, values in content["labels"].items():
        labels = Labels.model_validate(values)
        for name in ("seniority", "remote_type", "employment_type", "salary_min"):
            part = "salary" if name == "salary_min" else name
            assert (getattr(labels, name) is not None) == (part in content["evidence"][key])
