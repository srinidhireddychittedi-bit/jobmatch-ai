"""The saved evaluation data: complete, valid, and without reserved postings."""

import json

from jobmatch_ai.evals import recommendation_eval as evaluation
from jobmatch_ai.profile.models import CandidateProfile


def test_evaluation_labels_are_consistent() -> None:
    labels = json.loads(evaluation.LABELS.read_text())["labels"]
    profiles = json.loads(evaluation.PROFILES.read_text())["profiles"]
    reserved = set(json.loads(evaluation.HOLDOUT.read_text())["postings"])

    assert labels.keys() == profiles.keys()
    for name, judged in labels.items():
        CandidateProfile.model_validate(profiles[name])
        assert not reserved & judged.keys()  # the reserved postings stay unread
        for role, place, level in judged.values():
            assert role in (0, 1, 2)
            assert place in ("ok", "bad", "unknown") and level in ("ok", "off", "unknown")
