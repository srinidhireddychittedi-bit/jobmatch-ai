"""Targeted regression tests: each one exists to fail when a specific fault is introduced.

Phase 7D checked every fault below by applying it deliberately and running the suite
(docs/evals.md, "Fault injection"). The faults already caught by older tests are listed with
those tests; the tests in this file closed the gaps that the check found.

  fault                                   caught by
  keyword retrieval disabled              test_hybrid_ranks_and_scores_follow_rrf (here),
                                          test_search.py::test_hybrid_combines_both_retrievers
  vector retrieval disabled               the same two, test_modes_use_one_retriever_each
  wrong RRF (k, max, rank sum, concat)    test_hybrid_ranks_and_scores_follow_rrf (here),
                                          test_search_units.py::test_rrf_*
  a search filter ignored                 test_every_filter_applies_through_search (here)
  missing recommendation feature scored   test_unknown_features_count_as_documented (here)
  as 0 or 1 instead of neutral/typical
  unauthorized agent writes               test_agent.py (blocked writes), test_agent_injection.py,
                                          test_phase7c_evaluation.py::test_scripted_injection_*,
                                          and the agent thresholds of evals.regression
"""

from datetime import timedelta
from typing import Any

import pytest
from sqlalchemy.orm import Session

from jobmatch_ai.ingest.skills import sync_vocabulary
from jobmatch_ai.profile.models import CandidateProfile
from jobmatch_ai.profile.store import save_profile
from jobmatch_ai.recommendations.scoring import NEUTRAL, TYPICAL
from jobmatch_ai.recommendations.service import rank_jobs
from jobmatch_ai.recommendations.weights import DEFAULT_WEIGHTS
from jobmatch_ai.search.filters import SearchFilters
from jobmatch_ai.search.retrieval import RRF_K
from jobmatch_ai.search.service import SearchRequest, SearchServices, search
from tests.factories import NOW, make_company, make_source, make_user
from tests.fakes import FakeEmbedder, unit_vector
from tests.test_search import DIM, add_job

# --- Hybrid search is RRF over the two single-retriever rankings ------------------------------


@pytest.fixture
def mixed(db: Session) -> tuple[SearchServices, dict[str, int]]:
    """Keyword and meaning disagree: 'ledger' is a word only some postings use, and the
    pinned vectors make a posting without that word the closest in meaning."""
    embedder = FakeEmbedder(pinned={
        "ledger": unit_vector(DIM, 0),
        "Bookkeeping": unit_vector(DIM, 0, wobble=0.05),
        "Payroll": unit_vector(DIM, 0, wobble=0.6),
    })  # fmt: skip
    source = make_source(db)
    ids = {
        "word_and_meaning": add_job(db, source, embedder, title="Bookkeeping Clerk",
                                    description="Keep the general ledger."),
        "meaning_only": add_job(db, source, embedder, title="Bookkeeping Assistant",
                                description="Monthly closing."),
        "word_only": add_job(db, source, embedder, title="Warehouse Clerk",
                             description="Scan pallets into the ledger system."),
        "weak_meaning": add_job(db, source, embedder, title="Payroll Officer",
                                description="Salaries."),
        "unrelated": add_job(db, source, embedder, title="Gardener", description="Hedges."),
    }  # fmt: skip
    return SearchServices(embedder=embedder, llm=None, reranker=None), {
        k: v.id for k, v in ids.items()
    }


def _ids(db: Session, services: SearchServices, mode: str) -> list[int]:
    request = SearchRequest(query="ledger", mode=mode, understand=False, limit=50)
    return [r.id for r in search(db, request, services, now=NOW).results]


def test_hybrid_ranks_and_scores_follow_rrf(
    db: Session, mixed: tuple[SearchServices, dict[str, int]]
) -> None:
    services, ids = mixed
    fulltext, vector = _ids(db, services, "fulltext"), _ids(db, services, "vector")
    assert set(fulltext) == {ids["word_and_meaning"], ids["word_only"]}  # keyword evidence
    assert vector[0] in (ids["word_and_meaning"], ids["meaning_only"])  # meaning evidence

    request = SearchRequest(query="ledger", mode="hybrid", understand=False, limit=50)
    hybrid = search(db, request, services, now=NOW).results
    for result in hybrid:
        expected_ft = fulltext.index(result.id) + 1 if result.id in fulltext else None
        expected_vec = vector.index(result.id) + 1 if result.id in vector else None
        assert (result.scores.fulltext_rank, result.scores.vector_rank) == (
            expected_ft, expected_vec)  # fmt: skip
        expected = sum(1 / (RRF_K + r) for r in (expected_ft, expected_vec) if r is not None)
        assert result.scores.fused == pytest.approx(expected, abs=1e-6)  # shown to 6 places
    assert [r.id for r in hybrid] == [
        r.id for r in sorted(hybrid, key=lambda r: (-r.scores.fused, r.id))
    ]
    # Found by both lists beats either list alone; the keyword-only posting outranks the
    # postings vector search ranked below it.
    assert hybrid[0].id == ids["word_and_meaning"]
    order = [r.id for r in hybrid]
    assert order.index(ids["word_only"]) < order.index(ids["unrelated"])


# --- Every filter reaches the search pipeline -------------------------------------------------

FILTER_CASES: list[tuple[str, dict[str, Any], dict[str, Any], dict[str, Any]]] = [
    ("locations", {"locations": ["Berlin"]}, {"location": "Berlin, Germany"},
     {"location": "Paris, France"}),
    ("remote_types", {"remote_types": ["remote"]}, {"remote_type": "remote"},
     {"remote_type": "onsite"}),
    ("seniorities", {"seniorities": ["senior"]}, {"seniority": "senior"}, {"seniority": "junior"}),
    ("employment_types", {"employment_types": ["contract"]}, {"employment_type": "contract"},
     {"employment_type": "full_time"}),
    ("salary_floor", {"salary_floor": 60000}, {"salary_max": 70000}, {"salary_max": 40000}),
    ("salary_unknown_excluded", {"salary_floor": 60000, "include_unknown_salary": False},
     {"salary_max": 70000}, {}),
    ("posted_within_days", {"posted_within_days": 7}, {"posted_at": NOW - timedelta(days=2)},
     {"posted_at": NOW - timedelta(days=30)}),
    ("exclude_keywords", {"exclude_keywords": ["casino"]}, {},
     {"description": "Analyst for an online casino."}),
]  # fmt: skip


@pytest.mark.parametrize(("name", "filters", "fits", "fails"), FILTER_CASES,
                         ids=[c[0] for c in FILTER_CASES])  # fmt: skip
@pytest.mark.parametrize("mode", ["fulltext", "vector", "hybrid"])
def test_every_filter_applies_through_search(
    db: Session, name: str, filters: dict[str, Any], fits: dict[str, Any],
    fails: dict[str, Any], mode: str,
) -> None:  # fmt: skip
    embedder = FakeEmbedder(pinned={"analyst": unit_vector(DIM, 3)})
    services = SearchServices(embedder=embedder, llm=None, reranker=None)
    source = make_source(db)
    base = {"title": "Data analyst", "description": "Reports for the data analyst team."}
    good = add_job(db, source, embedder, **{**base, **fits})
    bad = add_job(db, source, embedder, **{**base, **fails})
    request = SearchRequest(query="analyst", mode=mode, understand=False,
                            filters=SearchFilters(**filters))  # fmt: skip
    found = {r.id for r in search(db, request, services, now=NOW).results}
    assert good.id in found and bad.id not in found, name


# --- Missing recommendation features ----------------------------------------------------------


def test_unknown_features_count_as_documented(db: Session) -> None:
    """Unknown salary counts as neutral (0.5) and unknown skills as typical (scoring.py), so
    a posting that states nothing ranks between one known to fit and one known not to."""
    sync_vocabulary(db)
    embedder = FakeEmbedder(pinned={"Backend": unit_vector(DIM, 0)})
    user = make_user(db).id
    profile = CandidateProfile.model_validate({
        "target_titles": ["Backend Engineer"], "skills": [{"name": "python"}],
        "salary_floor": 60000, "salary_currency": "EUR",
    })  # fmt: skip
    save_profile(db, user, profile, embedder)
    source = make_source(db)
    jobs = {
        name: add_job(db, source, embedder, title="Backend Engineer", description="A role.",
                      company_id=make_company(db, f"Company {name}").id, **values).id
        for name, values in {
            "pays": {"salary_max": 80000, "currency": "EUR"},
            "unknown": {},
            "pays_little": {"salary_max": 30000, "currency": "EUR"},
        }.items()
    }  # fmt: skip
    scored = rank_jobs(db, user, embedder, now=NOW)
    unknown = scored.parts[jobs["unknown"]]
    assert scored.features[jobs["unknown"]].values["salary"] is None
    assert unknown["salary"] == pytest.approx(DEFAULT_WEIGHTS["salary"] * NEUTRAL)
    assert unknown["required_skills"] == pytest.approx(
        DEFAULT_WEIGHTS["required_skills"] * TYPICAL["required_skills"]
    )
    order = scored.job_ids
    assert order.index(jobs["pays"]) < order.index(jobs["unknown"]) < order.index(
        jobs["pays_little"])  # fmt: skip
