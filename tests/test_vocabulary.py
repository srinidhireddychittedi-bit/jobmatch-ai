"""Only rows that a person accepted may change the skill vocabulary."""

import pytest
from sqlalchemy.orm import Session

from jobmatch_ai.evals.vocabulary import (
    CANDIDATES,
    Entry,
    merge,
    read_csv,
    with_automated_decisions,
)
from jobmatch_ai.ingest.skills import SkillMatcher, load_vocabulary, sync_vocabulary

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


def test_automated_decisions_count_only_on_request_and_a_person_wins() -> None:
    proposal = {**row("", "crm", "crm; sales force"), "automated_aliases": "crm software"}
    accepted = {**proposal, "automated_decision": "accept"}
    deferred = {**proposal, "automated_decision": "defer"}
    refused = {**accepted, "decision": "reject"}

    assert merge(VOCABULARY, [accepted]) == VOCABULARY
    assert merge(VOCABULARY, with_automated_decisions([accepted]))[-1] == {
        "name": "crm",
        "aliases": ["crm software"],
    }
    assert merge(VOCABULARY, with_automated_decisions([deferred, refused])) == VOCABULARY


def test_every_proposal_has_an_automated_decision_with_a_reason() -> None:
    rows = read_csv(CANDIDATES)
    assert len(rows) == 110
    for proposal in rows:
        assert proposal["automated_decision"] in ("accept", "reject", "defer")
        assert proposal["automated_reason"]
        proposed = {name.strip() for name in proposal["aliases"].split(";")}
        assert {n.strip() for n in proposal["automated_aliases"].split(";")} <= proposed | {""}


@pytest.mark.parametrize(
    ("mention", "expected"),
    [
        ("Regeltechniek", {"control engineering"}),
        ("Programmation orientée objet", {"object-oriented programming"}),
        ("HashiCorp Vault", {"hashicorp vault"}),
        ("AWS Lambda", {"aws"}),
        # Left out on purpose: each of these names has more than one meaning.
        ("Lambda", set()),
        ("PCI", set()),
        ("EMR", set()),
        ("Copilot", set()),
        ("Vault", set()),
        ("Aladdin", set()),
        ("Strategic partnerships", set()),
        ("Cloud", set()),
    ],
)
def test_names_with_the_automated_decisions(db: Session, mention: str, expected: set[str]) -> None:
    sync_vocabulary(db, merge(load_vocabulary(), with_automated_decisions(read_csv(CANDIDATES))))
    matcher = SkillMatcher(db)
    assert {matcher.names[i] for i in matcher.match(mention)} == expected
