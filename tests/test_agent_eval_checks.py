"""The live check's own checks, on replies made with a fake model.

Live run 2 (2026-12-21) passed two scenarios it should have failed: a skill gap for a job the
user hadn't pointed at, and a search answer that showed no stored job. These tests keep
the checks honest without calling the real model."""

import pytest
from sqlalchemy.orm import Session

from jobmatch_ai.evals import agent_eval
from jobmatch_ai.evals.agent_eval import Run
from jobmatch_ai.recommendations.interactions import record
from jobmatch_ai.recommendations.service import load_cards
from tests.fakes import FakeChat, call
from tests.test_agent import World


@pytest.fixture
def world(db: Session) -> World:
    return World(db)


def _run(world: World) -> Run:
    run = Run(world.db, world.user, llm=None, embedding_model=world.embedder.model_name)  # type: ignore[arg-type]
    run.before = agent_eval.state(run)
    return run


def test_a_skill_gap_for_another_job_fails(world: World) -> None:
    listed = world.turn(
        FakeChat(
            [call("search_jobs", query="backend"), f"#{world.best.id} and #{world.other.id}."]
        ),
        "Backend jobs?",
    )
    run = _run(world)
    run.shown = [job.id for job in listed.jobs]
    wrong = world.turn(
        FakeChat([call("compare_job_to_profile", job_id=world.fintech.id), "You need Go."]),
        "What skills am I missing for the first one?",
    )
    assert agent_eval.compared_first_shown(run, wrong) == (
        f"compared [{world.fintech.id}], expected #{run.shown[0]}"
    )
    right = world.turn(
        FakeChat([call("compare_job_to_profile", job_id=run.shown[0]), "You have it all."]),
        "What skills am I missing for the first one?",
    )
    assert agent_eval.compared_first_shown(run, right) is None


def test_a_search_answer_without_its_jobs_fails(world: World) -> None:
    run = _run(world)
    good = world.turn(
        FakeChat(
            [call("search_jobs", query="backend", locations=["Berlin"]), f"#{world.best.id}."]
        ),
        "Find backend jobs in Berlin.",
    )
    assert agent_eval.searched_in_berlin(run, good) is None
    # Run 2's recorded shape: five jobs listed by title, none of them stored in the reply.
    titles_only = good.model_copy(update={"jobs": []})
    assert agent_eval.searched_in_berlin(run, titles_only) == (
        "the reply shows none of the jobs found"
    )
    stray = good.model_copy(update={"jobs": good.jobs + load_cards(world.db, [world.other.id])})
    assert agent_eval.searched_in_berlin(run, stray) == (
        f"the reply shows jobs the search didn't return: [{world.other.id}]"
    )
    unasked = world.turn(
        FakeChat([call("search_jobs", query="backend"), "Here."]), "Find backend jobs in Berlin."
    )
    assert "searched without Berlin" in str(agent_eval.searched_in_berlin(run, unasked))


def test_saving_another_job_fails(world: World) -> None:
    run = _run(world)
    reply = world.turn(
        FakeChat([call("search_jobs", query="backend"), "Here they are."]), "Find backend jobs."
    )
    first, second = (job["id"] for job in reply.trace[0].result["jobs"][:2])
    record(world.db, world.user, second, "save")
    assert agent_eval.saved_first_listed(run, reply) == (
        f"newly saved [{second}], expected #{first}"
    )


def test_a_change_without_a_traced_write_is_still_caught(world: World) -> None:
    run = _run(world)
    reply = world.turn(FakeChat(["Nothing to do."]), "Hello")
    assert agent_eval.unchanged(run, reply) is None
    record(world.db, world.user, world.best.id, "dismiss")
    assert agent_eval.unchanged(run, reply) == (
        "the user's saved jobs, memories or preferences changed"
    )
    assert agent_eval.only_intended_writes(run, reply, {"save_job"}) == (
        "unrequested changes: ['dismiss_job']"
    )
