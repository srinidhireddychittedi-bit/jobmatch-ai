"""Recommendations on a real database: candidates, history, summaries and the API.

The vector of any text with "Backend" is pinned, so "similar" is under the test's control.
"""

from collections.abc import Iterator
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from jobmatch_ai.api.app import create_app
from jobmatch_ai.api.deps import get_current_user_id, get_embedder, get_resume_llm
from jobmatch_ai.config import get_settings
from jobmatch_ai.db.models import (
    Interaction,
    Job,
    JobSkill,
    ProfileEmbedding,
    RecommendationImpression,
    Skill,
)
from jobmatch_ai.db.session import get_session
from jobmatch_ai.ingest.skills import SkillMatcher, sync_vocabulary
from jobmatch_ai.llm.base import LLMError
from jobmatch_ai.profile.models import CandidateProfile
from jobmatch_ai.profile.store import save_profile
from jobmatch_ai.recommendations.explain import Explanation, summarise
from jobmatch_ai.recommendations.interactions import latest_decisions, record
from jobmatch_ai.recommendations.service import NoProfileError, rank_jobs, recommend, skill_gaps
from jobmatch_ai.recommendations.weights import DEFAULT_WEIGHTS
from tests.factories import NOW, make_company, make_source, make_user
from tests.fakes import FakeEmbedder, FakeLLM, unit_vector
from tests.test_search import add_job

PROFILE = CandidateProfile.model_validate(
    {
        "target_titles": ["Backend Engineer"],
        "seniority": "senior",
        "skills": [{"name": "python"}, {"name": "django"}],
        "locations": ["Berlin"],
    }
)


def embedder() -> FakeEmbedder:
    return FakeEmbedder(pinned={"Backend": unit_vector(384, 0)})


def add_skills(db: Session, job: Job, required: list[str], preferred: list[str] = []) -> None:  # noqa: B006
    ids = {s.name: s.id for s in db.scalars(select(Skill))}
    db.add_all(
        JobSkill(job_id=job.id, skill_id=ids[name], required=name in required)
        for name in [*required, *preferred]
    )
    db.flush()


class World:
    def __init__(self, db: Session) -> None:
        sync_vocabulary(db)
        self.db, self.embedder = db, embedder()
        self.user = make_user(db).id
        save_profile(db, self.user, PROFILE, self.embedder)
        source = make_source(db, attribution="Jobs via Source")
        acme = make_company(db, "Acme").id

        def job(title: str, **values: Any) -> Job:
            return add_job(db, source, self.embedder, title=title, description="A role.", **values)

        self.best = job("Backend Engineer", seniority="senior", location="Berlin", company_id=acme)
        self.silent = job("Backend Developer", company_id=acme)  # states nothing else
        self.far = job("Backend Lead", seniority="junior", location="Paris", company_id=acme)
        self.by_skill = job("Data Role", location="Berlin")  # found by its skills, not its title
        self.chef = job("Pastry Chef", location="Lyon")
        add_skills(db, self.best, ["python", "kafka"], ["docker"])
        add_skills(db, self.by_skill, ["python", "django"])

    def rank(self, **options: Any) -> list[int]:
        return rank_jobs(self.db, self.user, self.embedder, now=NOW, **options).job_ids

    def recommend(self, **options: Any) -> Any:
        return recommend(self.db, self.user, self.embedder, now=NOW, **options)

    def act(self, job: Job, kind: str) -> None:
        record(self.db, self.user, job.id, kind)


@pytest.fixture
def world(db: Session) -> World:
    return World(db)


# --- Ranking ----------------------------------------------------------------------------------


def test_cold_start_ranks_by_the_profile_alone(world: World) -> None:
    result = world.recommend(company_cap=5)

    assert not result.personalised and result.liked == result.dismissed == 0
    assert result.weights == pytest.approx(DEFAULT_WEIGHTS)
    ids = [job.id for job in result.results]
    # Known fit, then silent, then known mismatch, although all three are equally similar.
    assert ids.index(world.best.id) < ids.index(world.silent.id) < ids.index(world.far.id)
    assert ids[-1] == world.chef.id
    top = result.results[0]
    assert top.score == pytest.approx(sum(top.contributions.values()), abs=1e-3)
    assert top.attribution == "Jobs via Source"
    assert top.features["salary"] is None  # unknown stays visible as unknown
    found_by_skill = next(job for job in result.results if job.id == world.by_skill.id)
    assert "shares skills with you" in found_by_skill.explanation.found_by
    assert any("unknown for 3 of these 5 jobs" in note for note in result.notes)


def test_vector_ranking_uses_similarity_only(world: World) -> None:
    result = world.recommend(ranking="vector", company_cap=5)

    assert result.weights == {"semantic": 1.0}
    assert {job.id for job in result.results[:3]} == {world.best.id, world.silent.id, world.far.id}


def test_only_active_unique_jobs_are_recommended(world: World) -> None:
    world.best.status = "expired"
    world.silent.duplicate_of_id = world.far.id
    world.db.flush()

    assert not {world.best.id, world.silent.id} & set(world.rank())


def test_company_cap(world: World) -> None:
    acme = {world.best.id, world.silent.id, world.far.id}

    assert len(acme & set(world.rank(limit=3, company_cap=1))) == 1
    assert len(acme & set(world.rank(limit=3, company_cap=5))) == 3


def test_hide_mismatches_keeps_jobs_that_say_nothing(world: World) -> None:
    ids = world.rank(hide_mismatches=True)

    assert world.far.id not in ids and world.chef.id not in ids  # Paris and Lyon
    assert world.silent.id in ids


def test_configured_weights_change_the_order(world: World) -> None:
    ids = world.rank(base_weights={**dict.fromkeys(DEFAULT_WEIGHTS, 0.0), "required_skills": 1.0})

    assert ids[0] == world.by_skill.id  # 2 of 2 skills, the others 1 of 2 or unknown


def test_without_an_embedding_skills_still_work(world: World, db: Session) -> None:
    class Broken(FakeEmbedder):
        def embed_documents(self, texts: Any) -> Any:
            raise RuntimeError("no model")

    db.execute(ProfileEmbedding.__table__.delete())  # type: ignore[attr-defined]
    for ranking in ("weighted", "vector"):
        result = recommend(db, world.user, Broken(), now=NOW, ranking=ranking)
        assert {job.id for job in result.results} == {world.best.id, world.by_skill.id}
        assert "no embedding" in result.notes[0]
    # The next call with a working model repairs it.
    assert world.silent.id in world.rank()


def test_an_empty_profile_gives_an_empty_answer(db: Session) -> None:
    user = make_user(db).id
    save_profile(db, user, CandidateProfile(), embedder())

    result = recommend(db, user, embedder())

    assert result.results == [] and len(result.notes) == 2


def test_no_profile(db: Session) -> None:
    with pytest.raises(NoProfileError):
        rank_jobs(db, make_user(db).id, embedder())


# --- History ----------------------------------------------------------------------------------


def test_the_latest_decision_counts_and_repeats_dont(world: World, db: Session) -> None:
    for kind in ("save", "save", "save", "view", "dismiss"):
        world.act(world.best, kind)
    world.act(world.silent, "save")
    world.act(world.silent, "save")
    world.act(world.far, "view")

    decisions = latest_decisions(db, world.user)

    assert decisions.liked == [world.silent.id]
    assert decisions.dismissed == [world.best.id]
    assert db.scalar(select(func.count()).select_from(Interaction)) == 5


def test_repeated_saves_dont_change_the_weights(world: World) -> None:
    for job in (world.best, world.by_skill):
        world.act(job, "save")
    world.act(world.chef, "dismiss")
    before = world.recommend().weights
    for _ in range(5):
        world.act(world.best, "view")
        world.act(world.best, "save")

    assert world.recommend().weights == before


def test_decided_jobs_and_their_copies_dont_come_back(world: World) -> None:
    world.silent.duplicate_of_id = world.best.id  # the user saw the copy on another site
    world.db.flush()
    world.act(world.silent, "dismiss")
    world.act(world.far, "view")

    ids = world.rank()

    assert world.best.id not in ids
    assert world.far.id in ids  # a view isn't a decision


def test_personalisation_moves_similar_jobs_up(world: World, db: Session) -> None:
    """This user saves pastry jobs, against their profile. More pastry should follow."""
    source = make_source(db)
    bakery = FakeEmbedder(
        pinned={"Backend": unit_vector(384, 0), "Pastry": unit_vector(384, 9, wobble=0.1)}
    )
    # As unlike the profile as the pastry jobs, but newer: it wins as long as nothing is learned.
    gardener = add_job(db, source, bakery, title="Gardener", description="A role.", posted_at=NOW)
    pastry = [
        add_job(
            db,
            source,
            bakery,
            title=f"Pastry Cook {n}",
            description="A role.",
            posted_at=NOW - timedelta(days=5),
        )
        for n in range(4)
    ]
    for job in pastry[:3]:
        world.act(job, "save")

    cold = world.rank(personalised=False)
    assert cold.index(gardener.id) < cold.index(pastry[3].id)
    warm = world.rank()
    assert warm.index(pastry[3].id) < warm.index(gardener.id)
    assert warm[0] == world.best.id  # a few saves don't overrule the profile
    result = world.recommend()
    assert result.personalised and result.liked == 3
    assert result.weight_factors["semantic"] < 1  # the saved jobs are unlike the profile
    top = next(job for job in result.results if job.id == pastry[3].id)
    assert "Similar to jobs you saved" in top.explanation.reasons


def test_history_belongs_to_one_user(world: World, db: Session) -> None:
    before = world.rank()
    stranger = make_user(db).id
    for job in (world.best, world.silent, world.far):
        record(db, stranger, job.id, "dismiss")

    assert world.rank() == before


# --- Skill gaps -------------------------------------------------------------------------------


def test_skill_gaps_keep_required_preferred_and_unknown_apart(world: World, db: Session) -> None:
    world.act(world.best, "save")
    world.act(world.silent, "save")  # its skills aren't known
    world.act(world.by_skill, "save")

    gaps = skill_gaps(db, world.user)

    assert gaps.liked_jobs == 3 and gaps.jobs_with_known_skills == 2
    assert [(g.skill, g.jobs_requiring, g.jobs_preferring) for g in gaps.gaps] == [
        ("kafka", 1, 0),
        ("docker", 0, 1),
    ]


# --- Wording by an LLM ------------------------------------------------------------------------

FACTS = Explanation(
    matched_skills=["python"],
    missing_required_skills=["kafka"],
    missing_preferred_skills=[],
    reasons=["1 of the 2 required skills we recognised are in your profile"],
    concerns=["In Paris, not one of your places"],
    unknown=[],
    found_by=[],
)


@pytest.mark.parametrize(
    ("answer", "method"),
    [
        ({"text": "Your Python skills fit this job."}, "llm"),
        ({"text": "Your Python and Kubernetes skills fit."}, "template"),  # invented
        ({"text": "You know Kafka, which they need."}, "template"),  # missing, not known
        ({"text": "Your 7 years of Python fit."}, "template"),  # invented number
        ({"text": "You are an expert in Python."}, "template"),  # invented level
        ({"text": ""}, "template"),
        (LLMError("down"), "template"),
    ],
)
def test_llm_wording_is_checked(db: Session, answer: Any, method: str) -> None:
    sync_vocabulary(db)
    llm = FakeLLM([answer])
    text, used = summarise(llm, "Data Engineer", FACTS, SkillMatcher(db))

    assert used == method
    # The gap and the concern are always there, whoever wrote the first sentence.
    assert "Required, but not in your profile: kafka" in text
    assert "In Paris, not one of your places" in text
    assert "kafka" not in llm.calls[0][1]["content"]  # the model isn't told about gaps


# --- API --------------------------------------------------------------------------------------


@pytest.fixture
def client(world: World, db: Session) -> TestClient:
    def use_test_session() -> Iterator[Session]:
        yield db

    app = create_app()
    app.dependency_overrides[get_session] = use_test_session
    app.dependency_overrides[get_embedder] = lambda: world.embedder
    app.dependency_overrides[get_resume_llm] = lambda: FakeLLM(
        default={"text": "Your Python skills fit this job."}
    )
    app.dependency_overrides[get_current_user_id] = lambda: world.user
    return TestClient(app)


def test_the_whole_flow(client: TestClient, world: World, db: Session) -> None:
    first = client.get("/me/recommendations", params={"limit": 3}).json()
    best = first["results"][0]
    assert best["id"] == world.best.id and best["explanation"]["reasons"]
    shown = db.scalars(
        select(RecommendationImpression).order_by(RecommendationImpression.position)
    ).all()
    assert [(i.position, i.job_id) for i in shown] == [
        (n, job["id"]) for n, job in enumerate(first["results"], start=1)
    ]

    body = {"job_id": best["id"], "type": "save"}
    saved = client.post("/me/interactions", json=body)
    assert saved.status_code == 201
    assert client.post("/me/interactions", json=body).json() == saved.json()  # no second row
    assert [job["id"] for job in client.get("/me/saved").json()] == [best["id"]]
    assert client.get("/me/skill-gaps").json()["gaps"][0]["skill"] == "kafka"
    again = client.get("/me/recommendations").json()
    assert best["id"] not in [job["id"] for job in again["results"]]

    url = f"/me/recommendations/{best['id']}/summary"
    plain = client.get(url).json()
    assert plain["method"] == "template" and "kafka" in plain["summary"]
    assert client.get(url, params={"use_ai": True}).json()["method"] == "llm"

    assert client.delete(f"/me/interactions/{best['id']}").status_code == 204
    assert client.get("/me/saved").json() == []
    assert client.get("/me/recommendations").json()["results"][0]["id"] == best["id"]


def test_invalid_requests(client: TestClient, world: World) -> None:
    def status(url: str) -> int:
        return client.get(url).status_code

    assert status("/me/recommendations?limit=0") == 422
    assert status("/me/recommendations?limit=51") == 422
    assert status("/me/recommendations?ranking=magic") == 422
    assert status("/me/recommendations/999999/summary") == 404
    assert status(f"/me/recommendations/{2**70}/summary") == 422

    def act(**body: Any) -> int:
        return client.post("/me/interactions", json=body).status_code

    assert act(job_id=999999, type="save") == 404
    assert act(job_id=world.best.id, type="love") == 422
    assert act(job_id=world.best.id, type="save", user_id=1) == 422  # not for someone else
    assert client.delete("/me/interactions/999999").status_code == 404


def test_without_a_profile_the_api_says_what_to_do(client: TestClient) -> None:
    client.delete("/me/profile")

    for url in ("/me/recommendations", "/me/recommendations/1/summary"):
        response = client.get(url)
        assert response.status_code == 409
        assert "Save a profile" in response.json()["detail"]


def test_not_available_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JOBMATCH_ENVIRONMENT", "production")
    get_settings.cache_clear()
    try:
        paths = create_app().openapi()["paths"]
        assert not [path for path in paths if path.startswith("/me")]
    finally:
        get_settings.cache_clear()


def test_old_jobs_rank_below_new_ones(world: World, db: Session) -> None:
    source = make_source(db)
    new, old = (
        add_job(db, source, world.embedder, title="Backend", description=d, posted_at=when)
        for d, when in (("new", NOW), ("old", NOW - timedelta(days=90)))
    )
    ids = world.rank()

    assert ids.index(new.id) < ids.index(old.id)
