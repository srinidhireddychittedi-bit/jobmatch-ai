"""Only rows that a person accepted may change the skill vocabulary."""

import pytest

from jobmatch_ai.evals.vocabulary import CANDIDATES, Entry, merge, read_csv
from jobmatch_ai.ingest.skills import load_vocabulary

VOCABULARY: list[Entry] = [{"name": "sql", "aliases": []}, {"name": "go", "aliases": ["golang"]}]


def row(decision: str, skill: str, aliases: str = "") -> dict[str, str]:
    return {"decision": decision, "skill": skill, "aliases": aliases}


def test_only_accepted_rows_are_added() -> None:
    merged = merge(
        VOCABULARY,
        [
            row("accept", "crm", "crm software; customer relationship management"),
            row(" Accept ", "sql", "basic sql"),
            row("reject", "slack"),
            row("", "travel"),
        ],
    )
    assert merged == [
        {"name": "sql", "aliases": ["basic sql"]},
        {"name": "go", "aliases": ["golang"]},
        {"name": "crm", "aliases": ["crm software", "customer relationship management"]},
    ]
    assert VOCABULARY[0]["aliases"] == []  # the input isn't changed


def test_applying_twice_changes_nothing() -> None:
    rows = [row("accept", "crm", "crm software")]
    once = merge(VOCABULARY, rows)
    assert merge(once, rows) == once


@pytest.mark.parametrize(
    "bad", [row("accept", "golang"), row("accept", "rust", "golang"), row("yes", "rust")]
)
def test_conflicts_and_typos_are_errors(bad: dict[str, str]) -> None:
    with pytest.raises(ValueError):
        merge(VOCABULARY, [bad])


def test_the_proposals_fit_the_current_vocabulary() -> None:
    rows = read_csv(CANDIDATES)
    merge(load_vocabulary(), [{**r, "decision": "accept"} for r in rows])
