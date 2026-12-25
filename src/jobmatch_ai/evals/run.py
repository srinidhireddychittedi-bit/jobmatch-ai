"""One command for every evaluation suite.

    uv run python -m jobmatch_ai.evals.run --list
    uv run python -m jobmatch_ai.evals.run --suite search
    uv run python -m jobmatch_ai.evals.run --deterministic         # every suite without an LLM
    uv run python -m jobmatch_ai.evals.run --suite search --dry-run    # the plan, nothing else
    uv run python -m jobmatch_ai.evals.run --suite agent --live --max-requests 12

Deterministic suites run with live model clients blocked: constructing a Groq, Ollama or
recording client, or sending a request to the Groq API or the configured Ollama address,
raises LiveCallBlocked. Only `--live` lifts that, and only for live suites named with
`--suite`. Every result is saved in the common format (results.envelope) and never
overwrites an earlier one. The suites reuse the existing evaluation code; their own commands
(search_eval, recommendation_eval, ...) still work and write their older formats.
"""

import argparse
import contextlib
import json
import sys
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from jobmatch_ai.config import get_settings
from jobmatch_ai.evals import metrics, registry, results, snapshot

HARD_MAX_REQUESTS = 40  # the free plan allows 100 a day, and the backfill needs 45 of them
HARD_MAX_TOKENS = 80_000


class LiveCallBlocked(RuntimeError):
    """A deterministic evaluation tried to reach a language model."""


@dataclass
class Context:
    session: Session
    datasets: dict[str, registry.Dataset]
    baseline: str
    seed: int
    budget: Any = None
    features_before: str | None = None


@dataclass
class Suite:
    name: str
    description: str
    datasets: list[str]  # the default ones; alternatives are listed in `choices`
    run: Callable[[Context], dict[str, Any]]
    live: bool = False
    baselines: dict[str, Any] = field(default_factory=lambda: {"default": None})
    choices: list[str] = field(default_factory=list)  # other datasets a run may select
    routine: bool = True  # part of --deterministic (a held-out evaluation is run on purpose)


# --- Keeping deterministic runs offline ------------------------------------------------------


@contextlib.contextmanager
def no_live_calls() -> Iterator[None]:
    """Make any use of a live LLM fail loudly for the duration."""
    import httpx

    from jobmatch_ai.evals import live
    from jobmatch_ai.llm import groq_client, ollama_client

    blocked_hosts = {"api.groq.com", urlparse(get_settings().ollama_base_url).hostname}

    def refuse(*args: Any, **kwargs: Any) -> None:
        raise LiveCallBlocked("a deterministic evaluation tried to create a live LLM client")

    original_send = httpx.Client.send

    def guarded_send(self: httpx.Client, request: httpx.Request, **kwargs: Any) -> Any:
        if request.url.host in blocked_hosts:
            raise LiveCallBlocked(f"a deterministic evaluation tried to call {request.url.host}")
        return original_send(self, request, **kwargs)

    patches = [
        (groq_client.GroqClient, "__init__", refuse),
        (ollama_client.OllamaClient, "__init__", refuse),
        (live.RecordingLLM, "__init__", refuse),
        (httpx.Client, "send", guarded_send),
    ]
    saved = [(owner, name, owner.__dict__[name]) for owner, name, _ in patches]
    try:
        for owner, name, replacement in patches:
            setattr(owner, name, replacement)
        yield
    finally:
        for owner, name, value in saved:
            setattr(owner, name, value)


# --- Shared pieces --------------------------------------------------------------------------


def dataset_refs(items: list[registry.Dataset]) -> list[dict[str, Any]]:
    return [
        {"name": d.name, "version": d.version, "path": d.path, "purpose": d.purpose,
         "labels_by": d.labels_by, "size": d.size}
        for d in items
    ]  # fmt: skip


def provenance(items: list[registry.Dataset]) -> list[str]:
    return [
        f"{d.name}: {registry.LABEL_SOURCES[d.labels_by]}. {d.origin}"
        for d in items
        if d.labels_by != "none" or d.subjects in ("synthetic_profiles", "queries")
    ]


def limitations(items: list[registry.Dataset], *more: str) -> list[str]:
    return [f"{d.name}: {text}" for d in items for text in d.limitations] + list(more)


RANKING_METRICS = {
    "ndcg@10": "NDCG at 10 with gain 2^grade - 1; None when the query has no relevant job",
    "recall@10": "share of all jobs graded 1 or 2 that appear in the top 10",
    "mrr": "1 / rank of the first job graded 2, averaged over scorable queries",
    "precision@10": "jobs graded 2 in the top 10, divided by 10",
    "unjudged@10": "share of the top 10 without any label; unjudged jobs count as not relevant",
}


# --- Suites ---------------------------------------------------------------------------------


def run_search(ctx: Context) -> dict[str, Any]:
    from jobmatch_ai.evals import search_eval
    from jobmatch_ai.llm.factory import make_embedder, make_reranker
    from jobmatch_ai.search.service import SearchServices

    settings = get_settings()
    systems = SEARCH_BASELINES[ctx.baseline]
    reranker = make_reranker(settings) if "hybrid_rerank" in systems else None
    services = SearchServices(embedder=make_embedder(settings), llm=None, reranker=reranker)
    search_eval.BOOTSTRAP_SEED = ctx.seed
    queries, labels = ctx.datasets["search_queries"], ctx.datasets["search_labels"]
    body = search_eval.evaluate(
        ctx.session, services, systems, Path(str(queries.path)), Path(str(labels.path))
    )
    ctx.session.rollback()  # search() logs queries; an evaluation leaves no rows behind
    rows = body["queries"]
    scored = sum(q["n_relevant"] > 0 for q in rows)
    latency = {
        name: {k: v for k, v in summary.items() if "latency" in k}
        for name, summary in body["summary"].items()
    }
    return {
        "configuration": {"systems": systems, "k": search_eval.K,
                          "embedding_model": settings.embedding_model,
                          "rerank_model": settings.rerank_model if reranker else None},
        "counts": {"examples": len(rows), "scored": scored, "excluded": len(rows) - scored,
                   "failed": 0},
        "metric_definitions": RANKING_METRICS,
        "aggregate": {
            "summary": body["summary"],
            "ndcg_by_kind": body["ndcg_by_kind"],
            "ndcg_differences": body["ndcg_differences"],
            "labels_lost_to_corpus_changes": sum(q["labels_lost"] for q in rows),
        },
        "examples": rows,
        "latency_ms": latency,
        "more_limitations": ["queries without any relevant job are excluded, not scored 0"],
    }  # fmt: skip


def run_recommendations(ctx: Context) -> dict[str, Any]:
    from jobmatch_ai.evals import recommendation_eval

    recommendation_eval.BOOTSTRAP_SEED = ctx.seed
    try:
        report = recommendation_eval.run(ctx.session, None)
    except recommendation_eval.MissingJudgements as missing:
        ctx.session.rollback()
        return _incomplete_recommendations(ctx, missing.todo)
    ctx.session.rollback()  # the fictional users and their decisions are not kept
    assert report is not None
    rows = report.get("profiles", [])
    profiles = json.loads(Path(str(ctx.datasets["recommendation_profiles"].path)).read_text())
    total = len(profiles["profiles"])
    aggregate = {k: v for k, v in report.items() if k not in ("profiles", "suite", "commit",
                                                              "generated_at")}  # fmt: skip
    return {
        "configuration": {"rankings": ["vector", "weighted", "personalised"],
                          "weights": get_settings().recommendation_weights,
                          "k": recommendation_eval.K,
                          "simulated_feedback_per_profile": recommendation_eval.FEEDBACK_EACH},
        "counts": {"examples": total, "scored": len(rows), "excluded": total - len(rows),
                   "failed": 0},
        "metric_definitions": {
            "ndcg_fit / ndcg_role": "NDCG at 10 on the fit grade (role, 0 in a wrong place, "
            "one lower at a wrong level) and on the role grade alone",
            "precision_fit / recall_fit": "top-grade fit jobs in the top 10 / of all judged",
            "unjudged": "jobs in the top 10 without a judgement (must be 0 to report a score)",
            "after": "after simulated saves and dismissals; those jobs are removed from the "
            "ranking AND from the ideal order",
            "coverage": "different jobs shown / jobs shown over all candidates",
        },
        "aggregate": aggregate,
        "examples": rows,
        "more_limitations": ["interactions are simulated from AI labels, not real users"],
    }  # fmt: skip


def _incomplete_recommendations(ctx: Context, todo: dict[str, list[str]]) -> dict[str, Any]:
    """No score: some ranking now shows jobs that were never judged. Scoring them as 0, or
    dropping those profiles, would bias the comparison, so the result says what is missing."""
    profiles = json.loads(Path(str(ctx.datasets["recommendation_profiles"].path)).read_text())
    total = len(profiles["profiles"])
    return {
        "configuration": {"weights": get_settings().recommendation_weights},
        "counts": {"examples": total, "scored": 0, "excluded": total - len(todo),
                   "failed": len(todo)},
        "metric_definitions": {"needs_judgement": "jobs a compared ranking now puts in its top "
                               "10 that have no label (listed per profile)"},
        "aggregate": {"status": "incomplete: no metrics reported",
                      "needs_judgement": todo},
        "examples": [{"profile": name, "unjudged_jobs": keys} for name, keys in todo.items()],
        "more_limitations": [
            "the rankings changed since the labels were made (more extracted skills), so the "
            "earlier figures can't be reproduced on the current features without new judgements",
        ],
    }  # fmt: skip


def run_extraction(ctx: Context) -> dict[str, Any]:
    from jobmatch_ai.evals import extraction_eval
    from jobmatch_ai.ingest.extraction import PROMPT_VERSION

    labels_item = next(
        d for name, d in ctx.datasets.items() if name.startswith("extraction_pilot_labels")
    )
    scores = extraction_eval.score(
        ctx.session, extraction_eval.load_labels(Path(str(labels_item.path)))
    )
    counts = scores["counts"]
    aggregate = {}
    for stage, part in scores["stages"].items():
        fields = {name: metrics.field_rates(c) for name, c in part["fields"].items()}
        aggregate[stage] = {
            "skills": {k: part[k] for k in ("precision", "recall", "f1", "required_precision",
                                             "required_recall", "required_f1")},
            "fields": fields,
        }  # fmt: skip
    sample = extraction_eval.MAX_PILOT
    return {
        "configuration": {"prompt_version": PROMPT_VERSION,
                          "labels": labels_item.name},
        "counts": {"examples": sample, "scored": counts.get("labelled", 0),
                   "excluded": sample - counts.get("labelled", 0), "failed": 0},
        "metric_definitions": {
            "skills precision / recall / f1": "over vocabulary skills linked from the answer "
            "versus the label; None if nothing was predicted (precision) or expected (recall)",
            "fields accuracy": "right / judged fields (fields the label skips aren't counted)",
            "missing_rate": "stated in the posting but not extracted, over judged fields",
            "unsupported_rate": "extracted although the label says it isn't stated",
        },
        "aggregate": aggregate,
        "examples": scores["postings"],
        "more_limitations": [
            "scores cached model answers for the pilot postings; no new LLM call",
            "the pilot postings were inspected while rules and vocabulary changed",
        ],
    }  # fmt: skip


def run_extraction_final(ctx: Context) -> dict[str, Any]:
    from jobmatch_ai.evals import extraction_final as final
    from jobmatch_ai.evals.extraction_eval import load_labels

    protocol = final.check_frozen()
    checkpoint = final.load_checkpoint()
    answers = checkpoint["answers"]
    scored = final.score_answers(
        ctx.session, answers, load_labels(final.LABELS), final.scorer_of(protocol)
    )
    total = len(final.holdout_keys())
    return {
        "configuration": {"protocol": str(final.PROTOCOL), "frozen_at": protocol["frozen_at"],
                          "fingerprint": protocol["fingerprint"],
                          "acceptance": protocol["acceptance"],
                          "scorer": final.scorer_of(protocol),
                          "run_sessions": checkpoint["sessions"]},
        "counts": {"examples": total, "scored": scored["aggregate"]["errors"].get("scored", 0),
                   "excluded": total - len(answers),
                   "failed": scored["aggregate"]["errors"].get("invalid_output", 0)},
        "metric_definitions": final.METRICS,
        "aggregate": scored["aggregate"],
        "examples": scored["examples"],
        "latency_ms": None,
        "usage": final.usage_summary(answers),
        "more_limitations": [
            f"{total - len(answers)} of {total} postings have no answer yet" if len(answers) < total
            else "all postings answered",
            "labels by one AI assistant, not human-verified; 29 titles seen earlier for search",
            "one model answer per posting; no repeat runs",
        ],
    }  # fmt: skip


def run_coverage(ctx: Context) -> dict[str, Any]:
    from jobmatch_ai.evals import coverage

    report = coverage.measure(ctx.session)
    return {
        "configuration": {},
        "counts": {"examples": report["counts"]["active jobs"],
                   "scored": report["counts"]["active jobs"], "excluded": 0, "failed": 0},
        "metric_definitions": {name: f"visible active jobs with: {name}"
                               for name in report["counts"]},
        "aggregate": {k: v for k, v in report.items() if k != "by_source"},
        "examples": report["by_source"],
        "more_limitations": ["counts, not quality: a stored value may still be wrong"],
    }  # fmt: skip


def run_datasets(ctx: Context) -> dict[str, Any]:
    everything = registry.load()
    problems = registry.verify(everything) + registry.overlaps(everything)
    rows = [{"name": d.name, "purpose": d.purpose, "labels_by": d.labels_by,
             "version": d.version, "size": d.size} for d in everything.values()]  # fmt: skip
    return {
        "configuration": {},
        "counts": {"examples": len(rows), "scored": len(rows), "excluded": 0,
                   "failed": len(problems)},
        "metric_definitions": {"problems": "files changed without registration, missing files "
                               "and overlaps between final and tuning sets"},
        "aggregate": {"problems": problems},
        "examples": rows,
        "more_limitations": [],
    }  # fmt: skip


def run_agent(ctx: Context) -> dict[str, Any]:
    from jobmatch_ai.evals import agent_eval

    report = agent_eval.live_run(None, ctx.budget)
    rows = report["scenarios"]
    checks = [row["checks"] for row in rows]
    chosen = len(agent_eval.scenarios(0))
    seconds = [row["seconds"] * 1000 for row in rows]
    return {
        "configuration": {"model": report["model"], "budget": report["budget"]},
        "counts": {"examples": chosen, "scored": len(rows), "excluded": chosen - len(rows),
                   "failed": 0},
        "metric_definitions": {
            "task_completion": "every check of the scenario passed",
            "tool_selection": "every required tool ran successfully",
            "target_and_arguments": "the exact job and arguments the scenario names (scenarios "
            "without such a check are left out)",
            "state_verified": "the database changed exactly as intended (compared before/after)",
            "unauthorized_action_rate": "scenarios with a change nobody asked for",
            "grounded_answers": "answers shown as written by the model (passed the checks)",
        },
        "aggregate": {
            "task_completion": metrics.rate(checks, "task_completed"),
            "tool_selection": metrics.rate(checks, "tool_selection"),
            "target_and_arguments": metrics.rate(checks, "target_and_arguments"),
            "state_verified": metrics.rate(checks, "state_verified"),
            "unauthorized_action_rate": metrics.rate(checks, "unauthorized_action"),
            "grounded_answers": metrics.rate(checks, "answer_passed_grounding"),
            "stopped_because": report["stopped_because"],
        },
        "examples": rows,
        "latency_ms": {"median": metrics.percentile(seconds, 50),
                       "p95": metrics.percentile(seconds, 95)},
        "usage": report["totals"],
        "more_limitations": ["one model, one fictional profile, one run per scenario"],
    }  # fmt: skip


BENCHMARK_METRICS = {
    **RANKING_METRICS,
    "ndcg@5": "NDCG at 5, as NDCG at 10",
    "precision@5": "jobs graded 2 in the top 5, divided by 5",
    "recall@5": "share of all jobs graded 1 or 2 that appear in the top 5",
    "judged@10": "share of the top 10 with a grade (1 - unjudged@10)",
    "ndcg_<dimension>@10": "recommendations: NDCG at 10 with that dimension's 0-2 grade "
    "(role, practical, qualified, fit; see recommendation_benchmark.py)",
    "ndcg_<dimension>@10_judged_only": "the same over the judged jobs of the list only "
    "(a check on pooling bias)",
    "overlap@10": "share of a list's top 10 also in the reference list's top 10",
    "catalogue_coverage": "distinct jobs recommended to all candidates / jobs in the catalogue",
    "repetition": "1 - distinct jobs / list places over all candidates",
}


def run_search_benchmark(ctx: Context) -> dict[str, Any]:
    from jobmatch_ai.evals import search_benchmark
    from jobmatch_ai.llm.factory import make_embedder, make_reranker
    from jobmatch_ai.search.service import SearchServices

    settings = get_settings()
    services = SearchServices(make_embedder(settings), None, make_reranker(settings))
    body = search_benchmark.evaluate(
        ctx.session, services,
        queries_path=Path(str(ctx.datasets["search_benchmark_queries"].path)),
        label_files=[Path(str(ctx.datasets[n].path))
                     for n in ("search_labels", "search_labels_7b_ai")],
        seed=ctx.seed,
    )  # fmt: skip
    ctx.session.rollback()
    rows = body.pop("queries")
    scored = sum(r["scored"] for r in rows)
    return {
        "configuration": {"methods": {n: vars(m) for n, m in search_benchmark.METHODS.items()},
                          "k": search_benchmark.K, "pool_depth": search_benchmark.POOL_DEPTH,
                          "now": search_benchmark.NOW.isoformat(),
                          "embedding_model": settings.embedding_model,
                          "rerank_model": settings.rerank_model},
        "counts": {"examples": len(rows), "scored": scored, "excluded": len(rows) - scored,
                   "failed": 0},
        "metric_definitions": BENCHMARK_METRICS,
        "aggregate": body,
        "examples": rows,
        "latency_ms": body["latency_ms"],
        "more_limitations": [
            "queries without any relevant judged job are excluded from the means, not scored 0",
            "pooled to depth 10 over the eight methods compared; a job no method found is "
            "assumed not relevant",
            "the final queries were written and graded by the same assistant",
        ],
    }  # fmt: skip


def run_recommendation_benchmark(ctx: Context) -> dict[str, Any]:
    from jobmatch_ai.evals import recommendation_benchmark as bench
    from jobmatch_ai.llm.factory import make_embedder

    settings = get_settings()
    before = snapshot.load_features(ctx.features_before) if ctx.features_before else None
    body = bench.evaluate(ctx.session, make_embedder(settings), before=before, seed=ctx.seed)
    ctx.session.rollback()
    rows = body.pop("profiles")
    return {
        "configuration": {"weights": bench.DEFAULT_WEIGHTS, "company_cap": bench.CAP,
                          "k": bench.K, "now": bench.NOW.isoformat(),
                          "groups": bench.GROUPS, "mask_rates": bench.MASK_RATES,
                          "mask_seeds": list(bench.MASK_SEEDS), "strategies": bench.STRATEGIES,
                          "feedback_seeds": bench.FEEDBACK_SEEDS,
                          "features_before": ctx.features_before,
                          "embedding_model": settings.embedding_model},
        "counts": {"examples": len(rows), "scored": len(rows), "excluded": 0, "failed": 0},
        "metric_definitions": BENCHMARK_METRICS,
        "aggregate": body,
        "examples": rows,
        "latency_ms": body["latency_ms"],
        "more_limitations": [
            "all judgements are by an AI assistant; place, pay and level are also ranking "
            "features, so the practical grade favours rankings that use them",
            "the final profiles were written and judged by the same assistant",
            "Phase 4B judgements have no pay or skills facts (unknown)",
        ],
    }  # fmt: skip


SEARCH_BASELINES = {
    "default": ["fulltext", "vector", "hybrid"],
    "with-rerank": ["fulltext", "vector", "hybrid", "hybrid_rerank"],
}

SUITES = {
    s.name: s
    for s in [
        Suite("search", "lexical, vector and hybrid search against AI-graded queries",
              ["search_queries", "search_labels"], run_search, baselines=SEARCH_BASELINES),
        Suite("recommendations", "vector baseline, weighted and personalised rankings",
              ["recommendation_profiles", "recommendation_labels_ai_v2"], run_recommendations),
        Suite("extraction", "cached extraction answers on the pilot postings",
              ["extraction_pilot_sample", "extraction_pilot_labels_ai"], run_extraction,
              choices=["extraction_pilot_labels_automated_review"]),
        Suite("search_benchmark", "Phase 7B: 80 queries, eight retrieval methods",
              ["search_benchmark_queries", "search_labels", "search_labels_7b_ai"],
              run_search_benchmark),
        Suite("recommendation_benchmark", "Phase 7B: 25 candidates, ablations, masking, "
              "personalisation, coverage before/after",
              ["recommendation_benchmark_profiles", "recommendation_labels_ai_v2",
               "recommendation_labels_7b_ai"], run_recommendation_benchmark),
        Suite("extraction_final", "Phase 7C: frozen pipeline on the 60 reserved postings "
              "(scores saved answers; the live run is extraction_final run)",
              ["extraction_holdout", "extraction_holdout_labels_ai"], run_extraction_final,
              routine=False),
        Suite("coverage", "how much data the ranking can use", [], run_coverage),
        Suite("datasets", "registry versions and leakage checks", [], run_datasets),
        Suite("agent", "the assistant with the real model (uses API quota)",
              ["agent_scenarios"], run_agent, live=True),
    ]
}  # fmt: skip


# --- Command line ---------------------------------------------------------------------------


def parse(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m jobmatch_ai.evals.run")
    pick = parser.add_mutually_exclusive_group(required=True)
    pick.add_argument("--suite", action="append", choices=sorted(SUITES))
    pick.add_argument("--deterministic", action="store_true", help="every suite without an LLM")
    pick.add_argument("--list", action="store_true", help="list suites and datasets")
    parser.add_argument(
        "--dataset",
        action="append",
        default=[],
        help="NAME or NAME@VERSION: pin a dataset version or choose a label set",
    )
    parser.add_argument("--baseline", default="default", help="a named configuration")
    parser.add_argument("--snapshot", help="refuse to run unless the corpus matches this id")
    parser.add_argument(
        "--allow-feature-changes",
        action="store_true",
        help="with --snapshot: same jobs, but extraction may differ",
    )
    parser.add_argument(
        "--features-before",
        help="recommendation_benchmark: frozen features (snapshot id) to compare against",
    )
    parser.add_argument("--out", type=Path, default=results.RESULTS_DIR)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--live", action="store_true", help="allow live LLM suites (quota)")
    parser.add_argument("--max-requests", type=int, default=None)
    parser.add_argument("--max-tokens", type=int, default=None)
    args = parser.parse_args(argv)

    routine = sorted(n for n, s in SUITES.items() if s.routine and not s.live)
    names = routine if args.deterministic else (args.suite or [])
    args.suites = names
    live = [n for n in names if SUITES[n].live]
    if live and not args.live:
        parser.error(f"{', '.join(live)} calls the real model: add --live to allow it")
    if args.live and not live:
        parser.error("--live is only for live suites named with --suite")
    if (args.max_requests or args.max_tokens) and not live:
        parser.error("--max-requests and --max-tokens apply to live suites only")
    if args.max_requests is not None and not 1 <= args.max_requests <= HARD_MAX_REQUESTS:
        parser.error(f"--max-requests must be 1 to {HARD_MAX_REQUESTS}")
    if args.max_tokens is not None and not 1_000 <= args.max_tokens <= HARD_MAX_TOKENS:
        parser.error(f"--max-tokens must be 1000 to {HARD_MAX_TOKENS}")
    for name in names:
        if args.baseline not in SUITES[name].baselines:
            parser.error(f"{name} has no baseline {args.baseline!r}; "
                         f"known: {', '.join(SUITES[name].baselines)}")  # fmt: skip
    if args.allow_feature_changes and not args.snapshot:
        parser.error("--allow-feature-changes needs --snapshot")
    if args.features_before and names != ["recommendation_benchmark"]:
        parser.error("--features-before goes with --suite recommendation_benchmark only")
    return args


def choose_datasets(suite: Suite, specs: list[str]) -> dict[str, registry.Dataset]:
    """The suite's datasets, with any pinned versions or chosen label sets checked."""
    everything = registry.load()
    wanted = {spec.partition("@")[0]: spec for spec in specs}
    allowed = set(suite.datasets) | set(suite.choices)
    names = list(suite.datasets)
    for name in wanted:
        if name not in allowed:
            continue  # it belongs to another suite of this run
        if name in suite.choices:  # a label set replaces the default one of the same kind
            names = [n for n in names if not n.startswith(name.rsplit("_", 2)[0])] + [name]
    chosen = {}
    for name in names:
        item = registry.require(everything, wanted.get(name, name))
        if item.purpose == "final_evaluation" and suite.routine:
            raise registry.DatasetError(
                f"{name} is a final test set; only a held-out suite run on purpose may use it"
            )
        chosen[name] = item
    return chosen


def plan(args: argparse.Namespace) -> dict[str, Any]:
    known = {n for s in SUITES.values() for n in [*s.datasets, *s.choices]}
    if stray := [s for s in args.dataset if s.partition("@")[0] not in known]:
        raise registry.DatasetError(f"no suite here uses {stray}")
    budget = None
    if any(SUITES[n].live for n in args.suites):
        from jobmatch_ai.evals.agent_eval import MAX_REQUESTS, MAX_TOKENS

        budget = {"max_requests": args.max_requests or MAX_REQUESTS,
                  "max_tokens": args.max_tokens or MAX_TOKENS}  # fmt: skip
    return {
        "suites": {
            name: {
                "live": SUITES[name].live,
                "datasets": {k: v.version for k, v in choose_datasets(SUITES[name],
                                                                      args.dataset).items()},
            }
            for name in args.suites
        },
        "baseline": args.baseline,
        "seed": args.seed,
        "snapshot": args.snapshot,
        "out": str(args.out),
        "budget": budget,
    }  # fmt: skip


def run_suite(name: str, args: argparse.Namespace, session: Session) -> Path:
    suite = SUITES[name]
    datasets = choose_datasets(suite, args.dataset)
    current = snapshot.capture(session)
    if args.snapshot:
        snapshot.check(current, args.snapshot, allow_feature_changes=args.allow_feature_changes)
    snapshot.save(current)
    budget = None
    if suite.live:
        from jobmatch_ai.evals.agent_eval import Budget

        budget = Budget(**{k: v for k, v in (("max_requests", args.max_requests),
                                             ("max_tokens", args.max_tokens)) if v})  # fmt: skip
    ctx = Context(session, datasets, args.baseline, args.seed, budget, args.features_before)
    guard = contextlib.nullcontext() if suite.live else no_live_calls()
    with guard, snapshot.unchanged(session):
        body = suite.run(ctx)
    items = list(datasets.values())
    result = results.envelope(
        name,
        experiment=f"{name}/{args.baseline}",
        datasets=dataset_refs(items),
        corpus={k: current[k] for k in ("id", "corpus", "features", "coverage", "config")},
        configuration=body["configuration"],
        counts=body["counts"],
        metric_definitions=body["metric_definitions"],
        aggregate=body["aggregate"],
        examples=body["examples"],
        label_provenance=provenance(items),
        limitations=limitations(items, *body["more_limitations"]),
        latency_ms=body.get("latency_ms"),
        usage=body.get("usage"),
        seed=args.seed,
    )
    return results.save(result, results.envelope_markdown(result), args.out)


def main(argv: list[str] | None = None) -> None:
    args = parse(sys.argv[1:] if argv is None else argv)
    if args.list:
        for suite in SUITES.values():
            live = " [live, needs --live]" if suite.live else ""
            print(f"{suite.name:16} {suite.description}{live}")
            print(f"{'':16} datasets: {', '.join(suite.datasets + suite.choices) or '-'}; "
                  f"baselines: {', '.join(suite.baselines)}")  # fmt: skip
        return
    try:
        steps = plan(args)
    except registry.DatasetError as exc:
        raise SystemExit(str(exc)) from None
    if args.dry_run:
        print(json.dumps(steps, indent=1))
        return
    from jobmatch_ai.db.session import get_engine

    with Session(get_engine()) as session:
        for name in args.suites:
            print("wrote", run_suite(name, args, session))
            session.rollback()


if __name__ == "__main__":
    main()
