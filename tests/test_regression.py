"""The CI quality gate (evals/regression.py): fixtures, recorded vectors and thresholds.

The gate itself runs as its own CI step against a throwaway database; these tests check the
pieces that decide whether it passes, without a database or a model.
"""

import json
from pathlib import Path

import pytest

from jobmatch_ai.evals import registry, regression
from jobmatch_ai.ingest.enrich import embedding_text


def test_vectors_survive_packing() -> None:
    vector = [0.25, -1.5, 3.0]
    assert regression._unpack(regression._pack(vector)) == vector


def test_lookup_refuses_unrecorded_text(tmp_path: Path) -> None:
    path = tmp_path / "e.json"
    path.write_text(json.dumps({"model": "m", "dim": 1, "vectors": {
        "doc:known": regression._pack([1.0])}}))  # fmt: skip
    embedder = regression.LookupEmbedder(path)
    assert embedder.embed_documents(["known"]) == [[1.0]]
    with pytest.raises(KeyError, match="regression record"):
        embedder.embed_query("known")  # recorded as a document, not as a query


def test_every_fixture_text_has_a_recorded_vector() -> None:
    """Editing a posting or a query without `regression record` fails here, not in CI later."""
    fixture = json.loads(regression.FIXTURES.read_text())
    recorded = json.loads(regression.EMBEDDINGS.read_text())
    assert recorded["model"] == regression.MODEL
    vectors = recorded["vectors"]
    for world in (fixture, fixture["fusion"]):
        for job in world["jobs"].values():
            text = embedding_text(job["title"], job["company"], job["location"], job["description"])
            assert f"doc:{text}" in vectors, job["title"]
        for query in world["queries"]:
            assert f"query:{query['text']}" in vectors, query["text"]


def test_fixture_grades_name_existing_postings() -> None:
    fixture = json.loads(regression.FIXTURES.read_text())
    worlds = [(fixture["jobs"], [*fixture["queries"], *fixture["profiles"]]),
              (fixture["fusion"]["jobs"], fixture["fusion"]["queries"])]  # fmt: skip
    for jobs, items in worlds:
        for item in items:
            assert set(item["grades"]) <= set(jobs), item["id"]
            assert set(item["grades"].values()) <= {1, 2}


def test_fixtures_are_registered_and_unchanged() -> None:
    datasets = registry.load()
    assert registry.verify({name: datasets[name] for name in regression.DATASETS}) == []
    assert all(datasets[name].purpose == "regression" for name in regression.DATASETS)


def test_thresholds_hold_and_fail_as_written() -> None:
    body = {"a": {"b": 0.9}, "c": {"d": 2}, "e": {"f": None}}
    thresholds = [{"metric": "a.b", "min": 0.8}, {"metric": "c.d", "max": 1},
                  {"metric": "e.f", "min": 0.0}]  # fmt: skip
    verdicts = regression.evaluate(body, thresholds)
    assert [v["passed"] for v in verdicts] == [True, False, False]  # unmeasured fails


def test_every_threshold_names_a_check_and_a_bound() -> None:
    thresholds = json.loads(regression.THRESHOLDS.read_text())["thresholds"]
    parts = {"search", "recommendations", "grounding", "agent"}
    assert {t["metric"].split(".")[0] for t in thresholds} == parts
    for item in thresholds:
        assert ("min" in item) != ("max" in item), item["metric"]
        bound = item.get("min", item.get("max"))
        assert item["measured"] >= bound if "min" in item else item["measured"] <= bound


def test_regression_database_name_is_a_test_database(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(
        "JOBMATCH_TEST_DATABASE_URL", "postgresql+psycopg://u:p@h:5432/jobmatch_test"
    )
    assert regression.database_url().endswith("/jobmatch_regression_test")
    monkeypatch.setenv("JOBMATCH_TEST_DATABASE_URL", "postgresql+psycopg://u:p@h:5432/jobmatch")
    with pytest.raises(SystemExit):
        regression.database_url()
