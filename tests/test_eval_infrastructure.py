"""The Phase 7A evaluation infrastructure: runner, registry, snapshots, results, comparisons,
annotation and the guard against live model calls. No test here calls a real model."""

import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from sqlalchemy.orm import Session

from jobmatch_ai.evals import annotate, compare, registry, results, run, snapshot
from jobmatch_ai.evals.agent_eval import Budget, stop_reason
from tests.factories import make_job, make_source

# --- The command line ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("argv", "error"),
    [
        (["--suite", "agent"], "add --live"),
        (["--suite", "search", "--live"], "only for live suites"),
        (["--suite", "search", "--max-requests", "5"], "live suites only"),
        (["--suite", "agent", "--live", "--max-requests", "500"], "must be 1 to 40"),
        (["--suite", "agent", "--live", "--max-tokens", "10"], "must be 1000"),
        (["--suite", "search", "--baseline", "tuned"], "no baseline 'tuned'"),
        (["--suite", "coverage", "--allow-feature-changes"], "needs --snapshot"),
        (["--suite", "nonsense"], "invalid choice"),
        ([], "one of the arguments"),
    ],
)
def test_bad_arguments_are_refused(
    argv: list[str], error: str, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit):
        run.parse(argv)
    assert error in capsys.readouterr().err


def test_deterministic_means_every_suite_without_a_model() -> None:
    args = run.parse(["--deterministic"])
    assert "agent" not in args.suites
    assert set(args.suites) == {n for n, s in run.SUITES.items() if s.routine and not s.live}
    assert "extraction_final" not in args.suites  # a held-out evaluation is run on purpose


def test_a_dry_run_shows_the_plan_and_touches_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    run.main(["--suite", "search", "--suite", "extraction", "--dry-run",
              "--dataset", "extraction_pilot_labels_automated_review"])  # fmt: skip
    planned = json.loads(capsys.readouterr().out)
    assert set(planned["suites"]) == {"search", "extraction"}
    assert "extraction_pilot_labels_automated_review" in planned["suites"]["extraction"]["datasets"]
    assert "extraction_pilot_labels_ai" not in planned["suites"]["extraction"]["datasets"]
    assert planned["budget"] is None


def test_a_dataset_version_that_isnt_the_files_is_refused() -> None:
    with pytest.raises(SystemExit, match="not 000000000000"):
        run.main(["--suite", "search", "--dry-run", "--dataset", "search_labels@000000000000"])


def test_the_final_test_set_cant_be_selected() -> None:
    suite = run.Suite("x", "", ["extraction_holdout"], lambda ctx: {})
    with pytest.raises(registry.DatasetError, match="final test set"):
        run.choose_datasets(suite, [])


def test_the_listing_marks_live_suites(capsys: pytest.CaptureFixture[str]) -> None:
    run.main(["--list"])
    listing = capsys.readouterr().out
    assert "agent" in listing and "[live, needs --live]" in listing


# --- No accidental live calls ----------------------------------------------------------------


def test_live_clients_cant_be_created_in_a_deterministic_run() -> None:
    from jobmatch_ai.evals.live import RecordingLLM
    from jobmatch_ai.llm.groq_client import GroqClient
    from jobmatch_ai.llm.ollama_client import OllamaClient

    with run.no_live_calls():
        for make in (
            lambda: GroqClient(api_key="x", model="m"),
            lambda: OllamaClient(base_url="http://localhost:11434", model="m"),
            lambda: RecordingLLM(timeout=1, max_retries=0, model="m"),
        ):
            with pytest.raises(run.LiveCallBlocked):
                make()


def test_requests_to_a_model_provider_are_blocked_and_others_pass() -> None:
    sent: list[str] = []

    def answer(request: httpx.Request) -> httpx.Response:
        sent.append(request.url.host)
        return httpx.Response(200)

    client = httpx.Client(transport=httpx.MockTransport(answer))
    with run.no_live_calls():
        with pytest.raises(run.LiveCallBlocked, match="api.groq.com"):
            client.get("https://api.groq.com/openai/v1/models")
        client.get("https://huggingface.co/model")  # model downloads aren't LLM calls
    client.get("https://api.groq.com/openai/v1/models")  # restored afterwards
    assert sent == ["huggingface.co", "api.groq.com"]


@pytest.mark.parametrize(
    ("used", "tokens", "left", "reason"),
    [
        (0, 0, None, None),
        (16, 0, None, None),
        (17, 0, None, "request budget"),
        (0, 33_001, None, "token budget"),
        (0, 0, 49, "49 requests left"),
    ],
)
def test_the_live_budget_stops_before_a_scenario_could_overspend(
    used: int, tokens: int, left: int | None, reason: str | None
) -> None:
    found = stop_reason(Budget(max_requests=22, max_tokens=45_000), used, tokens, left)
    assert (found is None) if reason is None else (reason in str(found))


# --- Registry and leakage --------------------------------------------------------------------


def test_the_real_registry_matches_its_files_and_has_no_leakage() -> None:
    datasets = registry.load()
    assert registry.verify(datasets) == []
    assert registry.overlaps(datasets) == []
    holdout = datasets["extraction_holdout"]
    assert holdout.purpose == "final_evaluation" and "vocabulary" in holdout.restricted_uses
    assert any("29 of the 60" in line for line in holdout.exposure)  # not "completely unseen"
    assert all(d.labels_by != "human" for d in datasets.values())  # no human labels exist yet


def _entry(name: str, path: str, purpose: str, **more: Any) -> dict[str, Any]:
    return {"name": name, "path": path, "purpose": purpose, "labels_by": "ai",
            "subjects": "real_postings", "size": "", "origin": "", "exposure": [],
            "limitations": [], **more}  # fmt: skip


def _registry(tmp_path: Path, files: dict[str, Any], entries: list[dict[str, Any]]) -> Path:
    for name, content in files.items():
        (tmp_path / name).write_text(json.dumps(content))
    for entry in entries:
        entry["version"] = registry.checksum(tmp_path / entry["path"])
    path = tmp_path / "registry.json"
    path.write_text(json.dumps({"datasets": entries}))
    return path


def test_overlap_between_final_and_tuning_sets_is_found(tmp_path: Path) -> None:
    path = _registry(
        tmp_path,
        {"final.json": {"postings": ["a:1", "a:2"]},
         "tune.json": {"postings": ["a:2", "a:3"]},
         "graded.json": {"labels": {"q1": {"a:1": 2}}}},
        [_entry("final", "final.json", "final_evaluation", known_overlaps={"graded": 0}),
         _entry("tune", "tune.json", "tuning"),
         _entry("graded", "graded.json", "preliminary_evaluation")],
    )  # fmt: skip
    problems = registry.overlaps(registry.load(path), tmp_path)
    assert problems == [
        "final shares 1 postings with tune",
        "final shares 1 postings with graded; the registry documents 0",
    ]


def test_a_changed_file_and_a_wrong_version_are_caught(tmp_path: Path) -> None:
    path = _registry(tmp_path, {"d.json": {"postings": []}}, [_entry("d", "d.json", "regression")])
    datasets = registry.load(path)
    (tmp_path / "d.json").write_text('{"postings": ["edited"]}')
    assert "isn't the registered" in registry.verify(datasets, tmp_path)[0]
    with pytest.raises(registry.DatasetError, match="changed without being registered"):
        registry.require(datasets, "d", tmp_path)
    with pytest.raises(registry.DatasetError, match="not abc"):
        registry.require(datasets, "d@abc", tmp_path)


def test_reserved_data_is_refused_for_tuning_uses() -> None:
    holdout = registry.load()["extraction_holdout"]
    for use in ("vocabulary", "prompt", "extraction_rules"):
        with pytest.raises(registry.DatasetError, match="reserved"):
            registry.check_use(holdout, use)


def test_unknown_purposes_and_label_sources_are_refused(tmp_path: Path) -> None:
    path = _registry(tmp_path, {"d.json": {}}, [_entry("d", "d.json", "whatever")])
    with pytest.raises(registry.DatasetError, match="unknown purpose"):
        registry.load(path)


# --- Results ---------------------------------------------------------------------------------


def _result(**more: Any) -> dict[str, Any]:
    return results.envelope(
        "demo", experiment="demo/default", datasets=[{"name": "d", "version": "v"}],
        corpus=None, configuration={}, counts={"examples": 2, "scored": 1, "excluded": 1,
                                               "failed": 0},
        metric_definitions={"m": "a metric"}, aggregate={"m": None}, examples=[{"x": 1}],
        label_provenance=["AI"], limitations=["small"], seed=3, **more,
    )  # fmt: skip


def test_a_result_has_every_required_field_and_round_trips(tmp_path: Path) -> None:
    result = _result()
    for name in ("suite", "experiment", "generated_at", "commit", "working_tree_clean",
                 "datasets", "corpus", "configuration", "counts", "metric_definitions",
                 "aggregate", "examples", "label_provenance", "limitations", "seed"):  # fmt: skip
        assert name in result
    assert result["aggregate"]["m"] is None  # unmeasured stays None, not 0
    stem = results.save(result, results.envelope_markdown(result), tmp_path)
    assert json.loads(stem.with_suffix(".json").read_text()) == json.loads(json.dumps(result))
    assert "## Limitations" in stem.with_suffix(".md").read_text()


def test_counts_are_required() -> None:
    with pytest.raises(ValueError, match="failed"):
        results.envelope(
            "x", experiment="x", datasets=[], corpus=None, configuration={},
            counts={"examples": 1, "scored": 1, "excluded": 0}, metric_definitions={},
            aggregate={}, examples=[], label_provenance=[], limitations=[],
        )  # fmt: skip


def test_saving_never_overwrites_an_earlier_result(tmp_path: Path) -> None:
    result = _result()
    first = results.save(result, "a", tmp_path)
    second = results.save(result, "b", tmp_path)
    assert first != second and first.with_suffix(".md").read_text() == "a"


# --- Snapshots -------------------------------------------------------------------------------


def test_snapshots_tell_corpus_changes_from_feature_changes(db: Session, tmp_path: Path) -> None:
    source = make_source(db)
    job = make_job(db, source)
    make_job(db, source)
    before = snapshot.capture(db)
    assert snapshot.capture(db)["id"] == before["id"]  # same state, same id

    job.extraction_hash = job.content_hash  # the backfill extracted it
    db.flush()
    extracted = snapshot.capture(db)
    assert extracted["corpus"] == before["corpus"] and extracted["features"] != before["features"]
    snapshot.check(extracted, before["id"], allow_feature_changes=True)
    with pytest.raises(SystemExit, match="features"):
        snapshot.check(extracted, before["id"], allow_feature_changes=False)

    make_job(db, source)  # ingestion added a job
    grown = snapshot.capture(db)
    with pytest.raises(SystemExit, match="corpus"):
        snapshot.check(grown, before["id"], allow_feature_changes=True)
    change = snapshot.diff(before, grown)
    assert (change["added"], change["extraction_changed"], change["same_corpus"]) == (1, 1, False)

    path = snapshot.save(before, tmp_path)
    assert snapshot.save(before, tmp_path) == path and snapshot.load(before["id"], tmp_path)
    assert "description" not in path.read_text()  # keys and hashes only, no posting text


# --- Comparisons -----------------------------------------------------------------------------


def test_paired_comparison_uses_only_units_both_systems_scored() -> None:
    a = {"q1": 0.5, "q2": 1.0, "q3": None, "q4": 0.2}
    b = {"q1": 0.25, "q2": 0.5, "q3": 0.3}
    result = compare.paired(a, b, rounds=2000, seed=1)
    assert (result["units"], result["left_out"]) == (2, 2)
    assert result["difference"] == pytest.approx(0.375)  # (0.25 + 0.5) / 2
    assert result["relative"] == pytest.approx(0.375 / 0.375)
    assert result["wins_ties_losses"] == [2, 0, 0] and result["too_few_units"] is True
    assert compare.paired(a, b, rounds=2000, seed=1) == result  # same seed, same interval


def test_relative_difference_is_left_out_when_the_baseline_is_zero() -> None:
    assert compare.paired({"q": 0.5}, {"q": 0.0}, rounds=100)["relative"] is None
    assert compare.paired({"q": None}, {"q": 0.1})["units"] == 0


def test_subgroups_and_failure_categories() -> None:
    a = {"en1": 1.0, "en2": 0.5, "de1": 0.0}
    b = {"en1": 0.5, "en2": 0.5, "de1": 0.5}
    groups = compare.by_subgroup(a, b, lambda unit: unit[:2], rounds=500)
    assert groups["en"]["difference"] == pytest.approx(0.25)
    assert groups["de"]["difference"] == pytest.approx(-0.5)
    rows = [{"failure": "wrong job"}, {"failure": "wrong job"}, {"failure": "filter"}, {}]
    assert compare.failures(rows) == {"wrong job": 2, "filter": 1}


# --- Annotation ------------------------------------------------------------------------------


def _task() -> dict[str, Any]:
    items = [
        {"id": annotate.opaque("search", "q1", f"a:{n}"), "ref": {"query": "q1", "key": f"a:{n}"},
         "context": {"Query": "python"}, "job": {"title": f"Job {n}", "text": "..."}}
        for n in range(5)
    ]  # fmt: skip
    return annotate.page("search", items, limit=3, seed=7)


def test_task_pages_are_blind_shuffled_and_reproducible() -> None:
    task = _task()
    assert len(task["items"]) == 3 and task == _task() | {"created_at": task["created_at"]}
    html = annotate.render(task)
    assert '"ref"' not in html and "a:1" not in html  # what an item points at stays hidden
    assert "</script>" not in html.split("const TASK = ")[1].split(";\n")[0]


def test_an_export_is_checked_before_import(tmp_path: Path) -> None:
    task = _task()
    first, second = (item["id"] for item in task["items"][:2])
    good = {"task_id": task["task_id"], "annotator": "a.person", "labels": [
        {"id": first, "value": "2", "uncertain": True, "evidence": "Python"},
        {"id": second, "value": None, "unjudged": True}]}  # fmt: skip
    assert annotate.validate(task, good) == []
    bad = {
        **good,
        "task_id": "other",
        "annotator": " ",
        "labels": [{"id": first, "value": "7"}, {"id": "nope", "value": "1"}],
    }
    assert annotate.validate(task, bad) == [
        "the export belongs to another task page", "no annotator name",
        f"{first}: '7' isn't on the scale", "unknown item nope",
    ]  # fmt: skip

    (tmp_path / "task.json").write_text(json.dumps(task))
    (tmp_path / "export.json").write_text(json.dumps(good))
    saved = json.loads(
        annotate.import_labels(
            tmp_path / "task.json", tmp_path / "export.json", tmp_path / "h"
        ).read_text()
    )
    assert (saved["labels_by"], saved["annotator"], saved["judged"], saved["uncertain"]) == (
        "human", "a.person", 1, 1)  # fmt: skip
    assert saved["labels"][0]["ref"]["query"] == "q1"  # mapped back only at import
    (tmp_path / "export.json").write_text(json.dumps(bad))
    with pytest.raises(SystemExit, match="not imported"):
        annotate.import_labels(tmp_path / "task.json", tmp_path / "export.json", tmp_path / "h")


# --- Reproducible, offline runs --------------------------------------------------------------


def test_the_same_search_evaluation_twice_gives_the_same_scores(
    db: Session, tmp_path: Path
) -> None:
    """With a fixed corpus, labels and seed, a deterministic suite repeats exactly (no model
    call can happen inside: the guard would raise)."""
    from jobmatch_ai.evals import search_eval
    from jobmatch_ai.search.service import SearchServices
    from tests.fakes import FakeEmbedder
    from tests.test_search import add_job

    source = make_source(db)
    embedder = FakeEmbedder()
    jobs = [add_job(db, source, embedder, title=t) for t in
            ("Python Backend Developer", "Python Data Engineer", "Sales Manager")]  # fmt: skip
    key = {job.id: f"{source.name}:{job.external_id}" for job in jobs}
    (tmp_path / "q.json").write_text(json.dumps({"queries": [
        {"id": "q1", "kind": "keyword", "text": "python developer"},
        {"id": "q2", "kind": "keyword", "text": "sales"}]}))  # fmt: skip
    (tmp_path / "l.json").write_text(json.dumps({"labels": {
        "q1": {key[jobs[0].id]: 2, key[jobs[1].id]: 1, key[jobs[2].id]: 0},
        "q2": {key[jobs[2].id]: 2, "gone:1": 2}}}))  # fmt: skip
    services = SearchServices(embedder=embedder, llm=None, reranker=None)

    def once() -> dict[str, Any]:
        with run.no_live_calls():
            body = search_eval.evaluate(db, services, ["fulltext", "vector"],
                                        tmp_path / "q.json", tmp_path / "l.json")  # fmt: skip
        for row in body["queries"]:
            for system in ("fulltext", "vector"):
                row[system].pop("latency_ms")  # time is measured, not deterministic
        return {"queries": body["queries"], "diff": body["ndcg_differences"]}

    first = once()
    assert first == once()
    assert first["queries"][0]["fulltext"]["ndcg@10"] is not None
    assert first["queries"][1]["labels_lost"] == 1  # the label of a job no longer active


def test_a_suite_run_saves_a_complete_result(
    db: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = make_source(db)
    make_job(db, source)
    monkeypatch.setattr(snapshot, "SNAPSHOT_DIR", tmp_path / "snapshots")
    args = run.parse(["--suite", "coverage", "--out", str(tmp_path), "--seed", "5"])
    stem = run.run_suite("coverage", args, db)
    result = json.loads(stem.with_suffix(".json").read_text())
    assert result["format"] == "result-v1" and result["seed"] == 5
    assert result["counts"] == {"examples": 1, "scored": 1, "excluded": 0, "failed": 0}
    assert result["corpus"]["coverage"]["jobs"] == 1
    assert (tmp_path / "snapshots" / f"{result['corpus']['id']}.json").exists()
