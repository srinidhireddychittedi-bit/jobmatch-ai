"""Phase 7B experiment code: frozen features, rubric, scoring strategies, masking, judging,
search methods. Fake embedder and reranker only; no test calls a real model."""

import json
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from jobmatch_ai.db.models import Job, JobSkill
from jobmatch_ai.evals import judging, run, search_benchmark, snapshot
from jobmatch_ai.evals import recommendation_benchmark as bench
from jobmatch_ai.profile.models import CandidateProfile
from jobmatch_ai.recommendations.features import JobFeatures
from jobmatch_ai.search.service import SearchRequest, SearchServices, search
from tests.factories import make_job, make_skill, make_source
from tests.test_search import add_job, make_embedder
from tests.test_search_units import FakeReranker

# --- Frozen features -------------------------------------------------------------------------


def test_frozen_features_are_restored_inside_the_transaction(db: Session, tmp_path: Path) -> None:
    source = make_source(db)
    python, sql = make_skill(db, "python"), make_skill(db, "sql")
    job = make_job(db, source, seniority=None)
    db.add(JobSkill(job_id=job.id, skill_id=python.id, required=True))
    db.flush()
    frozen = snapshot.capture_features(db)
    path = snapshot.save_features(frozen, tmp_path)
    assert "A job." not in path.read_text()  # no posting text is kept

    job.seniority, job.extraction_hash = "senior", job.content_hash  # a backfill ran
    db.query(JobSkill).filter(JobSkill.job_id == job.id).delete()
    db.add(JobSkill(job_id=job.id, skill_id=sql.id, required=False))
    db.flush()
    assert snapshot.restore_features(db, snapshot.load_features(frozen["snapshot"], tmp_path)) == 1
    assert job.seniority is None and job.extraction_hash is None
    skills = db.execute(
        select(JobSkill.skill_id, JobSkill.required).where(JobSkill.job_id == job.id)
    )
    assert list(skills) == [(python.id, True)]
    assert snapshot.restore_features(db, frozen) == 0  # already the frozen state


def test_restoring_features_of_another_corpus_is_refused(db: Session) -> None:
    source = make_source(db)
    make_job(db, source)
    frozen = snapshot.capture_features(db)
    make_job(db, source)
    with pytest.raises(SystemExit, match="corpus"):
        snapshot.restore_features(db, frozen)


def test_an_experiment_fails_if_the_data_changes_while_it_runs(db: Session) -> None:
    source = make_source(db)
    job = make_job(db, source)
    with snapshot.unchanged(db):
        pass
    with pytest.raises(SystemExit, match="changed during the experiment"), snapshot.unchanged(db):
        job.extraction_hash = job.content_hash
        db.flush()


def test_features_before_goes_with_the_recommendation_benchmark_only(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit):
        run.parse(["--suite", "search_benchmark", "--features-before", "a-b"])
    assert "recommendation_benchmark only" in capsys.readouterr().err
    assert run.parse(["--suite", "recommendation_benchmark", "--features-before", "a-b"])


# --- Rubric and scoring ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("label", "expected"),
    [
        ((2, "ok", "ok", "ok", "ok"), {"role": 2, "practical": 2, "qualified": 2, "fit": 2}),
        ((2, "bad", "unknown", "ok", "ok"), {"role": 2, "practical": 0, "qualified": 2, "fit": 0}),
        ((2, "ok", "bad", "ok", "ok"), {"role": 2, "practical": 0, "qualified": 2, "fit": 2}),
        ((2, "ok", "ok", "off", "ok"), {"role": 2, "practical": 2, "qualified": 0, "fit": 1}),
        ((2, "ok", "ok", "ok", "unknown"), {"role": 2, "practical": 2, "qualified": 1, "fit": 2}),
        ((1, "ok", "ok", "ok", "no"), {"role": 1, "practical": 1, "qualified": 0, "fit": 1}),
        ((0, "ok", "ok", "ok", "ok"), {"role": 0, "practical": 0, "qualified": 0, "fit": 0}),
    ],
)
def test_the_three_kinds_of_relevance_are_graded_separately(
    label: bench.Label, expected: dict[str, int]
) -> None:
    assert {d: bench.grade(label, d) for d in bench.DIMENSIONS} == expected


def test_unknown_values_count_by_strategy() -> None:
    weights = {"semantic": 0.5, "location": 0.3, "required_skills": 0.2}
    values: dict[str, float | None] = {"semantic": 0.8, "location": None, "required_skills": None}
    # production: 0.5*0.8 + 0.3*0.5 (neutral) + 0.2*0.2 (typical skills) = 0.59
    assert bench.scorer(weights)(values) == pytest.approx(0.59)
    assert bench.scorer(weights, "pessimistic")(values) == pytest.approx(0.40)
    assert bench.scorer(weights, "renormalise")(values) == pytest.approx(0.8)  # 0.4 / 0.5
    assert bench.scorer(weights, "renormalise")({}) == 0.0


def test_old_judgements_get_unknown_pay_and_skills(tmp_path: Path) -> None:
    old, new = tmp_path / "old.json", tmp_path / "new.json"
    old.write_text(json.dumps({"labels": {"a": {"s:1": [2, "ok", "off"]}}}))
    new.write_text(json.dumps({"labels": {"a": {"s:1": [0, "bad", "bad", "ok", "no"],
                                                "s:2": [1, "ok", "ok", "ok", "ok"]}}}))  # fmt: skip
    labels = bench.load_labels(old, new)
    assert labels["a"]["s:1"] == (2, "ok", "unknown", "off", "unknown")  # the older one stays
    assert labels["a"]["s:2"] == (1, "ok", "ok", "ok", "ok")


def test_masking_hides_a_value_or_recomputes_the_place() -> None:
    job = Job(remote_type="remote", location="Berlin, Germany")
    item = JobFeatures(job=job, values={"location": 1.0, "salary": 0.5, "required_skills": 0.3})
    profile = CandidateProfile(locations=["Berlin"])
    assert bench.masked(item, "salary", profile)["salary"] is None
    assert bench.masked(item, "required_skills", profile)["required_skills"] is None
    # Without its place, a remote job is still assumed open to the candidate.
    assert bench.masked(item, "location", profile)["location"] == 1.0
    # Without its workplace, a Berlin job still matches the place.
    assert bench.masked(item, "remote_type", profile)["location"] == 1.0
    assert item.values["salary"] == 0.5  # the original is not changed
    assert bench.known(item, "remote_type") and not bench.known(JobFeatures(Job(), {}), "location")


def test_simulated_decisions_are_seeded_and_follow_the_practical_grade() -> None:
    practical = {1: 2, 2: 2, 3: 0, 4: 1, 5: 0, 6: 2, 7: 2, 8: 0, 9: 0}
    good, bad = bench.choose_feedback("x", 0, practical)
    assert len(good) == len(bad) == 3
    assert all(practical[j] == 2 for j in good) and all(practical[j] == 0 for j in bad)
    assert bench.choose_feedback("x", 0, practical) == (good, bad)


# --- Search ----------------------------------------------------------------------------------


def test_benchmark_methods_rank_like_the_production_search(db: Session) -> None:
    source = make_source(db)
    embedder = make_embedder()
    jobs = [("Backend Engineer", "Server-side APIs"), ("Backend Tester", "QA"),
            ("Frontend Engineer", "Frontend work"), ("Chef", "backend kitchen")]  # fmt: skip
    for title, text in jobs:
        add_job(db, source, embedder, title=title, description=text)
    services = SearchServices(embedder, None, FakeReranker())
    for name in search_benchmark.PRODUCTION:
        method = search_benchmark.METHODS[name]
        mode = (
            "hybrid"
            if method.fulltext and method.vector
            else "fulltext"
            if method.fulltext
            else "vector"
        )
        request = SearchRequest(query="backend", mode=mode, rerank=method.rerank, understand=False,
                                limit=10)  # fmt: skip
        expected = [r.id for r in search(db, request, services).results]
        assert search_benchmark.retrieve(db, services, "backend", method) == expected, name


def test_the_lexical_gate_keeps_only_jobs_the_text_search_found(db: Session) -> None:
    source = make_source(db)
    embedder = make_embedder()
    lexical = add_job(db, source, embedder, title="Backend Engineer", description="Server-side")
    add_job(db, source, embedder, title="Platform", description="Server-side systems")
    services = SearchServices(embedder, None, None)
    gate = search_benchmark.METHODS["hybrid_lexical_gate"]
    assert search_benchmark.retrieve(db, services, "backend", gate) == [lexical.id]


def test_phase_3_grades_win_over_new_ones(tmp_path: Path) -> None:
    first, second = tmp_path / "a.json", tmp_path / "b.json"
    first.write_text(json.dumps({"labels": {"q1": {"s:1": 2}}}))
    second.write_text(json.dumps({"labels": {"q1": {"s:1": 0, "s:2": 1}}}))
    assert search_benchmark.load_labels([first, second]) == {"q1": {"s:1": 2, "s:2": 1}}


def test_concentration_tells_how_much_of_a_gain_three_queries_carry() -> None:
    a = {"q1": 1.0, "q2": 0.5, "q3": 0.5, "q4": 0.5, "q5": 0.5}
    b = {"q1": 0.0, "q2": 0.5, "q3": 0.5, "q4": 0.5, "q5": 0.6}
    out = search_benchmark.concentration(a, b)
    assert out["total_gain"] == pytest.approx(0.9)
    assert out["top3_share"] == pytest.approx(1.0 / 0.9)  # more than all: others lost
    assert search_benchmark.concentration(b, a)["top3_share"] is None  # no gain at all


# --- Judging ---------------------------------------------------------------------------------


def test_excerpts_strip_markup_and_keep_requirement_sentences() -> None:
    text = "<p>Welcome to Acme.</p> We sell things. You have 5 years of Python experience. Lunch."
    out = judging.excerpt(text, 18, 200)
    assert out.startswith("Welcome to Acme.") and "<p>" not in out
    assert "5 years of Python experience" in out and "Lunch" not in out


def test_answers_are_validated_and_never_overwrite(tmp_path: Path) -> None:
    target = tmp_path / "labels.json"
    target.write_text(json.dumps({"labels_by": "ai", "labels": {}}))
    refs = {"aaa": {"unit": "backend", "key": "s:1"}, "bbb": {"unit": "backend", "key": "s:2"}}
    assert judging.merge("candidate", refs, "aaa 2 ok unknown ok partial\n", target) == 1
    assert json.loads(target.read_text())["labels"]["backend"]["s:1"] == [2, "ok", "unknown", "ok",
                                                                          "partial"]  # fmt: skip
    with pytest.raises(SystemExit, match="already"):
        judging.merge("candidate", refs, "aaa 1 ok ok ok ok", target)
    with pytest.raises(SystemExit, match="unknown id"):
        judging.merge("candidate", refs, "zzz 1 ok ok ok ok", target)
    with pytest.raises(ValueError, match="level"):
        judging.merge("candidate", refs, "bbb 1 ok ok maybe ok", target)
    with pytest.raises(ValueError):
        judging.merge("search", refs, "bbb 3", target)
    human = tmp_path / "human.json"
    human.write_text(json.dumps({"labels_by": "human", "labels": {}}))
    with pytest.raises(SystemExit, match="not an AI label file"):
        judging.merge("search", refs, "bbb 1", human)


def test_reading_sheets_show_no_method_or_rank(db: Session) -> None:
    source = make_source(db)
    job = make_job(db, source, title="Backend Engineer")
    key = f"{source.name}:{job.external_id}"
    text, refs = judging.sheet(db, "search", {"q1": [key]}, {"q1": "backend"})
    assert "Backend Engineer" in text and "q1: backend" in text
    assert list(refs.values()) == [{"unit": "q1", "key": key}]
    assert not any(word in text for word in ("hybrid", "vector", "fulltext", "rank"))


def test_latency_summary_uses_percent_ranks() -> None:
    from jobmatch_ai.evals import metrics

    summary = metrics.latency_summary([float(v) for v in range(1, 101)])
    assert summary == {"median": 50.0, "p95": 95.0, "calls": 100}


def test_audit_focus_keeps_only_disputed_7b_items(tmp_path: Path) -> None:
    from unittest.mock import patch

    from jobmatch_ai.evals import annotate

    (tmp_path / "recommendation_benchmark_profiles.json").write_text(
        json.dumps({"profiles": {"p": {"target_titles": ["X"]}}})
    )
    labels = {
        "a": [2, "ok", "ok", "ok", "ok"],
        "b": [2, "bad", "ok", "ok", "ok"],
        "c": [1, "ok", "unknown", "ok", "partial"],
        "d": [0, "ok", "ok", "ok", "no"],
    }
    (tmp_path / "recommendation_labels_7b_ai.json").write_text(
        json.dumps({"labels": {"p": labels}})
    )
    jobs = {k: {"title": k} for k in labels}
    with patch.object(annotate, "_postings", return_value=jobs):
        items = annotate.candidate_items(None, tmp_path, focus="7b")  # type: ignore[arg-type]
    assert sorted(i["ref"]["key"] for i in items) == ["b", "c"]


def test_language_groups_use_the_detectors_names() -> None:
    from jobmatch_ai.evals.extraction_eval import language

    text = "Wir suchen eine Person, die mit uns und für unsere Kunden arbeitet und das Team stärkt."
    assert language(text) == "German"
