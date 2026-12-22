"""Phase 7B search benchmark: 80 queries, every retrieval method under the same conditions.

  uv run python -m jobmatch_ai.evals.run --suite search_benchmark          # score and save
  uv run python -m jobmatch_ai.evals.search_benchmark pool                 # judging still to do

Methods are built from the production retrieval functions, so a method here is the same
code path as in the app, only with a different setting:

  fulltext, vector, hybrid, hybrid_rerank   the four production modes (RRF k = 60)
  hybrid_k10 / k30 / k100                   RRF with another constant
  hybrid_lexical_gate                       hybrid, but only jobs the full-text search found

The 60 postings reserved for the final extraction test are left out of every method, so that
judging the pools never shows them (the Phase 3 suite still searches the whole index).

The development queries (Phase 3's 44) choose a setting; the final queries (36 new) only
confirm it. Nothing here changes the production default.
"""

import argparse
import json
import random
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import ColumnElement, select, tuple_
from sqlalchemy.orm import Session

from jobmatch_ai.db.models import Job, Source
from jobmatch_ai.evals import compare, metrics
from jobmatch_ai.evals.search_eval import _all_keys as active_keys
from jobmatch_ai.search.filters import SearchFilters, filter_conditions
from jobmatch_ai.search.query_understanding import parse_with_rules
from jobmatch_ai.search.rerank import RERANK_TOP_N, rerank
from jobmatch_ai.search.retrieval import (
    CANDIDATES_PER_RETRIEVER,
    RRF_K,
    fulltext_ids,
    reciprocal_rank_fusion,
    vector_ids,
)
from jobmatch_ai.search.service import SearchServices, _load_jobs

DATA = Path("evals/data")
QUERIES = DATA / "search_benchmark_queries.json"
LABEL_FILES = (DATA / "search_labels.json", DATA / "search_labels_7b_ai.json")
NEW_LABELS = DATA / "search_labels_7b_ai.json"
K = 10
POOL_DEPTH = 10
NOW = datetime(2026, 12, 22, 12, tzinfo=UTC)  # fixed, so date filters give the same answer


def not_reserved() -> ColumnElement[bool]:
    reserved = [
        tuple(k.split(":", 1))
        for k in json.loads((DATA / "extraction_holdout.json").read_text())["postings"]
    ]
    held = select(Job.id).join(Source).where(tuple_(Source.name, Job.external_id).in_(reserved))
    return Job.id.not_in(held)


def conditions_for(filters: SearchFilters | None) -> list[ColumnElement[bool]]:
    return [*filter_conditions(filters or SearchFilters(), NOW), not_reserved()]


@dataclass(frozen=True)
class Method:
    fulltext: bool
    vector: bool
    k: int = RRF_K
    rerank: bool = False
    lexical_gate: bool = False


METHODS = {
    "fulltext": Method(True, False),
    "vector": Method(False, True),
    "hybrid": Method(True, True),
    "hybrid_rerank": Method(True, True, rerank=True),
    "hybrid_k10": Method(True, True, k=10),
    "hybrid_k30": Method(True, True, k=30),
    "hybrid_k100": Method(True, True, k=100),
    "hybrid_lexical_gate": Method(True, True, lexical_gate=True),
}
PRODUCTION = ("fulltext", "vector", "hybrid", "hybrid_rerank")
VARIANTS = ("hybrid_k10", "hybrid_k30", "hybrid_k100", "hybrid_lexical_gate")
# Decided before any final query was scored. The variant chosen on development is added.
CONFIRMATORY = [("hybrid", "vector"), ("hybrid", "fulltext"), ("hybrid_rerank", "hybrid")]


def retrieve(
    session: Session,
    services: SearchServices,
    text: str,
    method: Method,
    limit: int = K,
    filters: SearchFilters | None = None,
) -> list[int]:
    conditions = conditions_for(filters)
    lexical = (
        fulltext_ids(session, text, conditions, CANDIDATES_PER_RETRIEVER) if method.fulltext else []
    )
    semantic: list[int] = []
    if method.vector:
        vector = services.embedder.embed_query(text)
        semantic = vector_ids(
            session, vector, services.embedder.model_name, conditions, CANDIDATES_PER_RETRIEVER
        )
    if method.lexical_gate and lexical:
        found = set(lexical)
        semantic = [j for j in semantic if j in found]
    candidates = reciprocal_rank_fusion(lexical, semantic, k=method.k)
    if method.rerank and services.reranker is not None:
        head = candidates[: max(limit, RERANK_TOP_N)]
        jobs = {
            job_id: row[0] for job_id, row in _load_jobs(session, [c.job_id for c in head]).items()
        }
        candidates = rerank(text, head, jobs, services.reranker)
    return [c.job_id for c in candidates[:limit]]


def load_queries(path: Path = QUERIES) -> list[dict[str, Any]]:
    return list(json.loads(path.read_text())["queries"])


def load_labels(files: Sequence[Path] = LABEL_FILES) -> dict[str, dict[str, int]]:
    """All grades by query. A pair graded in two files keeps the first file's grade (the
    Phase 3 labels win, so the historical baseline is never changed by a new judgement)."""
    merged: dict[str, dict[str, int]] = {}
    for path in files:
        if not path.exists():
            continue
        for query, grades in json.loads(path.read_text())["labels"].items():
            for key, grade in grades.items():
                merged.setdefault(query, {}).setdefault(key, grade)
    return merged


def pool(
    session: Session,
    services: SearchServices,
    queries: Sequence[dict[str, Any]],
    labels: dict[str, dict[str, int]],
) -> dict[str, list[str]]:
    """Per query, the jobs any method puts in its top POOL_DEPTH that have no grade yet,
    shuffled so the order says nothing about the method or the rank."""
    keys = active_keys(session)
    todo = {}
    for query in queries:
        found = {
            j
            for method in METHODS.values()
            for j in retrieve(session, services, query["text"], method, POOL_DEPTH)
        }
        missing = sorted(keys[j] for j in found if keys[j] not in labels.get(query["id"], {}))
        random.Random(query["id"]).shuffle(missing)
        if missing:
            todo[query["id"]] = missing
    return todo


def _scores(ids: list[int], grades: dict[int, int]) -> dict[str, float | None]:
    return {
        "ndcg@5": metrics.ndcg_at_k(ids, grades, 5),
        "ndcg@10": metrics.ndcg_at_k(ids, grades, 10),
        "precision@5": metrics.precision_at_k(ids, grades, 5, min_grade=2),
        "precision@10": metrics.precision_at_k(ids, grades, 10, min_grade=2),
        "recall@5": metrics.recall_at_k(ids, grades, 5),
        "recall@10": metrics.recall_at_k(ids, grades, 10),
        "mrr": metrics.reciprocal_rank(ids, grades, min_grade=2),
        "judged@10": 1 - (metrics.unjudged_at_k(ids, grades, 10) or 0.0),
        "relevant_shown@10": sum(grades.get(j, 0) >= 1 for j in ids[:10]) / 10,
    }


def satisfying(session: Session, constraints: dict[str, Any], strict: bool) -> set[int]:
    """Jobs that meet a query's structured constraints, decided by the production filters.
    strict: an unknown salary does not count as meeting a salary floor."""
    filters = SearchFilters(**constraints, include_unknown_salary=not strict)
    return set(session.scalars(select(Job.id).where(*conditions_for(filters))))


def filter_check(
    session: Session, services: SearchServices, query: dict[str, Any], lists: dict[str, list[int]]
) -> dict[str, Any]:
    """For a query with constraints: did the rule parser read them, and how many of the top 10
    meet them, without filters and with the intended filters applied?"""
    wanted = query["constraints"]
    parsed = parse_with_rules(query["text"]).to_filters().model_dump()
    allowed, known = satisfying(session, wanted, False), satisfying(session, wanted, True)
    filtered = retrieve(
        session, services, query["text"], METHODS["hybrid"], K, SearchFilters(**wanted)
    )
    return {
        "id": query["id"],
        "text": query["text"],
        "constraints": wanted,
        "parser_read": {field: parsed.get(field) == value for field, value in wanted.items()},
        "meets_without_filters": {
            name: sum(j in allowed for j in ids) / len(ids) if ids else None
            for name, ids in lists.items()
        },
        "known_to_meet_without_filters": {
            name: sum(j in known for j in ids) / len(ids) if ids else None
            for name, ids in lists.items()
        },
        "hybrid_with_filters": {
            "results": len(filtered),
            "known_to_meet": sum(j in known for j in filtered) / len(filtered)
            if filtered
            else None,
        },
    }


def evaluate(
    session: Session,
    services: SearchServices,
    *,
    queries_path: Path = QUERIES,
    label_files: Sequence[Path] = LABEL_FILES,
    seed: int = 0,
    timing_rounds: int = 3,
) -> dict[str, Any]:
    queries = load_queries(queries_path)
    labels = load_labels(label_files)
    keys = active_keys(session)
    id_of = {key: job_id for job_id, key in keys.items()}
    methods = {n: m for n, m in METHODS.items() if not m.rerank or services.reranker is not None}

    retrieve(session, services, "warm-up", METHODS["hybrid_rerank"], 1)
    rows: list[dict[str, Any]] = []
    filters: list[dict[str, Any]] = []
    latency: dict[str, list[float]] = {name: [] for name in methods}
    for query in queries:
        grades = {id_of[k]: g for k, g in labels.get(query["id"], {}).items() if k in id_of}
        lists = {}
        for name, method in methods.items():
            for _ in range(timing_rounds):
                started = time.perf_counter()
                lists[name] = retrieve(session, services, query["text"], method)
                latency[name].append((time.perf_counter() - started) * 1000)
        relevant = sum(g >= 1 for g in grades.values())
        rows.append(
            {
                **{f: query[f] for f in ("id", "split", "kind", "language", "text")},
                "relevant_judged": relevant,
                "scored": relevant > 0,
                "lists": {name: [keys[j] for j in ids] for name, ids in lists.items()},
                "metrics": {name: _scores(ids, grades) for name, ids in lists.items()},
            }
        )
        if "constraints" in query:
            filters.append(filter_check(session, services, query, lists))
    return analyse(rows, latency, filters, seed)


def _per_unit(rows: list[dict[str, Any]], method: str, metric: str) -> dict[str, float | None]:
    return {r["id"]: r["metrics"][method][metric] for r in rows if r["scored"]}


def concentration(a: Mapping[str, float | None], b: Mapping[str, float | None]) -> dict[str, Any]:
    """How much of a mean gain the three queries with the largest gains account for."""
    diffs = sorted(
        ((u, (a[u] or 0.0) - (b[u] or 0.0)) for u in a.keys() & b.keys()), key=lambda d: -d[1]
    )
    total = sum(d for _, d in diffs)
    top = sum(d for _, d in diffs[:3])
    return {
        "total_gain": total,
        "top3_gain": top,
        "top3_share": top / total if total > 0 else None,
        "largest": [[u, round(d, 3)] for u, d in diffs[:3]],
        "smallest": [[u, round(d, 3)] for u, d in diffs[-3:]],
    }


def analyse(
    rows: list[dict[str, Any]],
    latency: dict[str, list[float]],
    filters: list[dict[str, Any]],
    seed: int,
) -> dict[str, Any]:
    names = list(latency)
    measures = list(rows[0]["metrics"][names[0]])
    summary: dict[str, Any] = {}
    for split in ("development", "final", "all"):
        part = [r for r in rows if r["scored"] and split in ("all", r["split"])]
        summary[split] = {
            "queries_scored": len(part),
            "queries_without_relevant": sum(
                1 for r in rows if not r["scored"] and split in ("all", r["split"])
            ),
            "methods": {
                name: {m: metrics.mean([r["metrics"][name][m] for r in part]) for m in measures}
                for name in names
            },
        }
    dev = [r for r in rows if r["split"] == "development"]
    final = [r for r in rows if r["split"] == "final"]
    candidates = [v for v in VARIANTS + ("hybrid",) if v in names]
    chosen = max(
        candidates,
        key=lambda v: (
            metrics.mean(list(_per_unit(dev, v, "ndcg@10").values())) or 0.0,
            v == "hybrid",
        ),
    )

    def pairs(part: list[dict[str, Any]], which: list[tuple[str, str]]) -> dict[str, Any]:
        out = {}
        for a, b in which:
            if a in names and b in names:
                xa, xb = _per_unit(part, a, "ndcg@10"), _per_unit(part, b, "ndcg@10")
                out[f"{a} - {b}"] = {
                    **compare.paired(xa, xb, seed=seed),
                    "concentration": concentration(xa, xb),
                }
        return out

    exploratory = CONFIRMATORY + [(v, "hybrid") for v in VARIANTS] + [("vector", "fulltext")]
    confirmatory = CONFIRMATORY + ([(chosen, "hybrid")] if chosen != "hybrid" else [])
    groups = {}
    for field in ("kind", "language"):
        group_of = {r["id"]: str(r[field]) for r in rows}
        groups[field] = {
            f"{a} - {b}": compare.by_subgroup(
                _per_unit(rows, a, "ndcg@10"),
                _per_unit(rows, b, "ndcg@10"),
                group_of.__getitem__,
                seed=seed,
            )
            for a, b in CONFIRMATORY
            if a in names
        }
    return {
        "summary": summary,
        "chosen_on_development": chosen,
        "comparisons": {
            "development (exploratory)": pairs(dev, exploratory),
            "final (confirmatory)": pairs(final, confirmatory),
        },
        "subgroups_all_queries": groups,
        "latency_ms": {name: metrics.latency_summary(values) for name, values in latency.items()},
        "filters": filters,
        "queries": rows,
    }


def main() -> None:
    from jobmatch_ai.config import get_settings
    from jobmatch_ai.db.session import get_engine
    from jobmatch_ai.llm.factory import make_embedder, make_reranker

    parser = argparse.ArgumentParser(prog="python -m jobmatch_ai.evals.search_benchmark")
    parser.add_argument("command", choices=["pool"])
    parser.add_argument("--out", type=Path, required=True, help="where the pool is written")
    args = parser.parse_args()
    settings = get_settings()
    services = SearchServices(make_embedder(settings), None, make_reranker(settings))
    with Session(get_engine()) as session:
        todo = pool(session, services, load_queries(), load_labels())
        args.out.write_text(json.dumps(todo, indent=1))
        print({"queries": len(todo), "pairs": sum(map(len, todo.values()))})
        session.rollback()


if __name__ == "__main__":
    main()
