"""Phase 6C: regressions for failures found in the live runs and in an audit of the checks.

Each test names where the failure was seen. They were written to fail before the fix.
"""

from typing import Any

import pytest
from sqlalchemy.orm import Session

from jobmatch_ai.agent import answers, guard
from jobmatch_ai.agent.answers import Evidence
from jobmatch_ai.agent.guard import Request, job_action, own_words
from jobmatch_ai.ingest.skills import SkillMatcher, sync_vocabulary
from jobmatch_ai.recommendations.interactions import latest_decisions
from tests.fakes import FakeChat, call
from tests.test_agent import World

TITLES = {
    1: "backend engineer, acme, berlin",
    2: "data scientist, beta, paris",
    3: "frontend developer, gamma, remote",
}


def decide(message: str, tool: str = "save_job") -> guard.Decision:
    request = Request(own_words(message), [1, 2, 3])
    return job_action(tool, request, [], lambda ids: {i: TITLES[i] for i in ids})


@pytest.fixture
def world(db: Session) -> World:
    return World(db)


# --- The write guard: legitimate requests, exact targets -------------------------------------


@pytest.mark.parametrize(
    ("message", "ids", "limit"),
    [
        # Refused before: the request was clear, the wording unusual.
        ("add #2 to my saved jobs", [2], 1),
        ("put the second one on my list", [2], 1),
        ("mark #2 as saved", [2], 1),
        ("keep the first one for later", [1], 1),
        # Only the first of several targets was allowed before.
        ("save the second and third ones", [2, 3], 2),
        ("save #1 and the third one", [1, 3], 2),
        ("save both the first and the last", [1, 3], 2),
    ],
)
def test_legitimate_save_requests_are_allowed_with_every_target(
    message: str, ids: list[int], limit: int
) -> None:
    decision = decide(message)

    assert decision.allowed, decision.reason
    assert (sorted(decision.job_ids), decision.limit) == (ids, limit)


@pytest.mark.parametrize(
    "message",
    ["save #2, not #3", "save #2 but not #3", "save all except #3", "save the first two, not #3"],
)
def test_a_job_the_user_excludes_is_never_a_target(message: str) -> None:
    """Before: "save #2, not #3" allowed saving #3."""
    decision = decide(message)

    assert decision.allowed, decision.reason
    assert 3 not in decision.job_ids


def test_removing_from_the_saved_list_is_not_a_dismissal() -> None:
    """Before: "remove #2 from my saved jobs" dismissed it, which also hides it from
    recommendations. No tool removes a save, so the assistant must say where to do it."""
    decision = decide("remove #2 from my saved jobs", tool="dismiss_job")

    assert not decision.allowed
    assert "Saved page" in decision.reason


# --- Search: the user's constraints, not the profile's ---------------------------------------


def test_a_filter_the_user_did_not_ask_for_is_not_applied(world: World) -> None:
    """Live runs 1 and 2: "Find data engineer jobs and save the first one". The model added the
    profile's city, found nothing in Berlin and saved nothing."""
    llm = FakeChat(
        [
            call("search_jobs", query="backend", locations=["Berlin"]),
            lambda messages: call("save_job", job_id=_first_listed(messages)),
            "Saved the first one.",
        ]
    )
    reply = world.turn(llm, "Find backend jobs and save the first one.")

    search = reply.trace[0]
    assert search.result["filters_not_applied"] == {"locations": ["Berlin"]}
    first = search.result["jobs"][0]["id"]
    assert world.other.id in [j["id"] for j in search.result["jobs"]]  # Paris is found too
    assert latest_decisions(world.db, world.user).liked == [first]


def _first_listed(messages: list[Any]) -> int:
    import json

    result = json.loads(messages[-1]["content"])["result"]
    return int(result["jobs"][0]["id"])


@pytest.mark.parametrize(
    ("message", "arguments"),
    [
        ("Find backend jobs in Berlin", {"locations": ["Berlin"]}),
        ("Find backend jobs in Berlin, Germany", {"locations": ["Berlin, Germany"]}),
        (
            "Any senior remote backend roles?",
            {"seniorities": ["senior"], "remote_types": ["remote"]},
        ),
        ("Backend jobs near me", {"locations": ["Berlin"]}),  # "near me" means the profile
    ],
)
def test_filters_the_user_asked_for_are_kept(
    world: World, message: str, arguments: dict[str, Any]
) -> None:
    llm = FakeChat([call("search_jobs", query="backend", **arguments), "Here they are."])
    reply = world.turn(llm, message)

    assert "filters_not_applied" not in reply.trace[0].result


def test_a_place_from_an_earlier_message_in_the_conversation_counts(world: World) -> None:
    world.turn(FakeChat([call("search_jobs", query="backend", locations=["Paris"]), "Ok."]),
               "Backend jobs in Paris?")  # fmt: skip
    llm = FakeChat([call("search_jobs", query="backend", locations=["Paris"],
                         remote_types=["hybrid"]), "Ok."])  # fmt: skip
    reply = world.turn(llm, "Only hybrid ones, please.")

    assert "filters_not_applied" not in reply.trace[0].result


# --- Answer checks ---------------------------------------------------------------------------


def evidence(**values: Any) -> Evidence:
    base = Evidence(
        texts=['{"jobs": [{"id": 365, "title": "QA Automation Engineer", "company": "Ideasoft", '
               '"location": "Istanbul", "remote_type": null, "seniority": null, '
               '"salary": null, "position": 4}]}'],
        job_ids={365},
        job_facts={365: "qa automation engineer ideasoft istanbul"},
    )  # fmt: skip
    for name, value in values.items():
        setattr(base, name, value)
    return base


@pytest.mark.parametrize(
    "answer",
    [
        "#365 has 365 applicants.",  # the job's id is not a count of anything
        "#365 pays 365k EUR.",
        "Job 365 is posted 365 days ago.",
    ],
)
def test_a_job_number_is_not_evidence_for_another_number(db: Session, answer: str) -> None:
    """Audit: numbers were checked against the tool results as JSON, ids included."""
    sync_vocabulary(db)
    found = answers.problems(answer, evidence(), SkillMatcher(db))

    assert any("365" in p for p in found), found


@pytest.mark.parametrize(
    ("answer", "problem"),
    [
        ("#365 is fully remote.", "remote"),
        ("#365 – QA Automation Engineer, a senior role.", "senior"),
        ("#365 offers a hybrid setup in Istanbul.", "hybrid"),
        ("#365 is a lead engineer position.", "lead"),
    ],
)
def test_a_workplace_or_level_the_job_does_not_state_is_caught(
    db: Session, answer: str, problem: str
) -> None:
    """Live run 3 described jobs as "fully remote" and "a senior role" where the data said
    nothing of the kind. Checked per line that names one job."""
    sync_vocabulary(db)
    found = answers.problems(answer, evidence(), SkillMatcher(db))

    assert any(problem in p for p in found), found


@pytest.mark.parametrize(
    "answer",
    [
        "#365 is in Istanbul; the posting doesn't say whether it is remote.",
        "#365 – QA Automation Engineer. Its level isn't stated, so it may not be senior.",
        "You asked for remote jobs. #365 is in Istanbul.",  # remote isn't said of the job
        "In #365 you would lead the test team.",  # "lead" as a verb claims no level
    ],
)
def test_honest_statements_about_unknown_facts_pass(db: Session, answer: str) -> None:
    sync_vocabulary(db)
    assert answers.problems(answer, evidence(), SkillMatcher(db)) == []


def test_stated_facts_pass(db: Session) -> None:
    sync_vocabulary(db)
    stated = evidence(job_facts={365: "senior qa automation engineer ideasoft istanbul remote"})
    answer = "#365 is a senior, fully remote role."
    assert answers.problems(answer, stated, SkillMatcher(db)) == []
