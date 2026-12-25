"""Does embedding postings in batches of 16 instead of 64 change search results?

    uv run python experiments/embedding_batch_retrieval.py --database-url <url of a COPY>

Fix plan item 7 (docs/fix-plan-7c.md). Phase 8B lowered JOBMATCH_EMBEDDING_BATCH_SIZE from 64
to 16 for memory; vectors then differ slightly, because each batch is padded to its longest
text. This re-embeds every stored posting twice, with 64 and with 16 (in chunks of 64 jobs, as
the sync does), and runs the Phase 7B search benchmark (80 queries; every method except
reranking) on four versions of the vectors:

  stored   the vectors as the database holds them
  b64      all re-embedded with batch 64
  b16      all re-embedded with batch 16
  mixed    every other posting from b64, the rest from b16: a database where old vectors stay
           and new syncs add batch-16 ones

It rewrites job_embeddings, so it refuses the configured application database: run it on a
throwaway copy. Query vectors are one text at a time, so batch size doesn't affect them.
No LLM is called. The result goes to evals/results/embedding_batch_retrieval_<time>_<commit>.
"""

import argparse
import math
from pathlib import Path
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from jobmatch_ai.config import get_settings
from jobmatch_ai.db.models import Company, Job, JobEmbedding
from jobmatch_ai.db.session import make_engine
from jobmatch_ai.evals import compare, registry, search_benchmark
from jobmatch_ai.evals.results import save, stamp, working_tree_clean
from jobmatch_ai.evals.run import dataset_refs, provenance
from jobmatch_ai.ingest.enrich import embedding_text
from jobmatch_ai.ingest.sync import EMBED_COMMIT_EVERY
from jobmatch_ai.llm.embeddings import FastEmbedEmbedder
from jobmatch_ai.search.service import SearchServices

METHODS = [m for m, spec in search_benchmark.METHODS.items() if not spec.rerank]
METRICS = ("ndcg@10", "recall@10")
DATASETS = ("search_benchmark_queries", "search_labels", "search_labels_7b_ai")


def texts(session: Session, model: str) -> dict[int, str]:
    rows = session.execute(
        select(Job.id, Job.title, Company.name, Job.location, Job.description)
        .join(JobEmbedding, JobEmbedding.job_id == Job.id)
        .outerjoin(Company, Company.id == Job.company_id)
        .where(JobEmbedding.model_name == model)
        .order_by(Job.id)
    )
    return {r.id: embedding_text(r.title, r.name or "", r.location, r.description) for r in rows}


def embed(model: str, batch: int, by_id: dict[int, str]) -> dict[int, list[float]]:
    embedder = FastEmbedEmbedder(model, batch_size=batch)
    ids, out = list(by_id), dict[int, list[float]]()
    for start in range(0, len(ids), EMBED_COMMIT_EVERY):
        chunk = ids[start : start + EMBED_COMMIT_EVERY]
        out |= dict(zip(chunk, embedder.embed_documents([by_id[i] for i in chunk]), strict=True))
    return out


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


def vector_differences(a: dict[int, list[float]], b: dict[int, list[float]]) -> dict[str, Any]:
    largest = max(max(abs(x - y) for x, y in zip(a[i], b[i], strict=True)) for i in a)
    return {"largest_component_difference": round(largest, 6),
            "lowest_cosine": round(min(cosine(a[i], b[i]) for i in a), 6),
            "identical_vectors": sum(a[i] == b[i] for i in a), "vectors": len(a)}  # fmt: skip


def benchmark(
    session: Session,
    vectors: dict[int, list[float]],
    model: str,
    services: SearchServices,
    data: list[registry.Dataset],
) -> list[dict[str, Any]]:
    for job_id, vector in vectors.items():
        session.execute(update(JobEmbedding).where(JobEmbedding.job_id == job_id,
                                                   JobEmbedding.model_name == model)
                        .values(embedding=vector))  # fmt: skip
    session.commit()
    queries, *labels = (Path(str(d.path)) for d in data)
    body = search_benchmark.evaluate(session, services, queries_path=queries,
                                     label_files=labels, timing_rounds=1)  # fmt: skip
    session.rollback()
    rows: list[dict[str, Any]] = body["queries"]
    return rows


def compare_runs(base: list[dict[str, Any]], other: list[dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for method in METHODS:
        same = sum(a["lists"][method][:10] == b["lists"][method][:10]
                   for a, b in zip(base, other, strict=True))  # fmt: skip
        out[method] = {"queries_with_identical_top10": same, "queries": len(base)}
        for metric in METRICS:
            first = {r["id"]: r["metrics"][method][metric] for r in other if r["scored"]}
            second = {r["id"]: r["metrics"][method][metric] for r in base if r["scored"]}
            out[method][metric] = compare.paired(first, second)
    return out


def markdown(report: dict[str, Any]) -> str:
    lines = [f"# Embedding batch 16 vs 64: search results ({report['generated_at']}, "
             f"{report['commit']})", "", report["question"], "",
             "## Vectors", "", "| | largest difference | lowest cosine | identical |",
             "|---|---|---|---|"]  # fmt: skip
    for name, v in report["vectors"].items():
        lines.append(f"| {name} | {v['largest_component_difference']} | {v['lowest_cosine']} | "
                     f"{v['identical_vectors']} of {v['vectors']} |")  # fmt: skip
    lines += ["", "## Search, against all vectors re-embedded with batch 64", "",
              "| versus b64 | method | identical top 10 | NDCG@10 difference [95 % CI] |",
              "|---|---|---|---|"]  # fmt: skip
    for name, methods in report["comparisons"].items():
        for method, c in methods.items():
            d = c["ndcg@10"]
            low, high = d.get("ci95") or (math.nan, math.nan)
            lines.append(f"| {name} | {method} | {c['queries_with_identical_top10']} of "
                         f"{c['queries']} | {d.get('difference', math.nan):+.4f} "
                         f"[{low:+.4f}, {high:+.4f}] |")  # fmt: skip
    lines += ["", "## Limits", "", *[f"- {item}" for item in report["limitations"]], ""]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--database-url", required=True, help="a throwaway copy, never the app's")
    args = parser.parse_args()
    settings = get_settings()
    url = make_url(args.database_url)
    if (
        url.database == make_url(settings.database_url).database
        and url.port == make_url(settings.database_url).port
    ):
        raise SystemExit("refusing to rewrite the vectors of the configured application database")
    model = settings.embedding_model
    known = registry.load()
    data = [registry.require(known, name) for name in DATASETS]  # stops if a file changed
    engine = make_engine(args.database_url)
    with Session(engine) as session:
        by_id = texts(session, model)
        stored = {
            r.job_id: list(map(float, r.embedding))
            for r in session.execute(
                select(JobEmbedding.job_id, JobEmbedding.embedding).where(
                    JobEmbedding.model_name == model
                )
            )
        }
        b64, b16 = embed(model, 64, by_id), embed(model, 16, by_id)
        mixed = {i: (b64 if n % 2 == 0 else b16)[i] for n, i in enumerate(by_id)}
        services = SearchServices(embedder=FastEmbedEmbedder(model), llm=None, reranker=None)
        runs = {name: benchmark(session, vectors, model, services, data)
                for name, vectors in (("stored", stored), ("b16", b16), ("mixed", mixed),
                                      ("b64", b64))}  # fmt: skip
        benchmark(session, stored, model, services, data)  # leave the copy as it was
    engine.dispose()
    report = stamp(
        "embedding_batch_retrieval",
        question="Do search results change when postings are embedded in batches of 16 "
                 "instead of 64, or when both kinds of vector are mixed in one database?",
        configuration={"model": model, "jobs": len(by_id), "methods": METHODS,
                       "chunk": EMBED_COMMIT_EVERY, "benchmark": "Phase 7B, 80 queries "
                       "(development and final), labels search_labels + search_labels_7b_ai",
                       "database": f"copy {url.database} (personal-data tables left empty)"},
        datasets=dataset_refs(data),
        label_provenance=provenance(data),
        working_tree_clean=working_tree_clean(),
        vectors={"b16 vs b64": vector_differences(b16, b64),
                 "stored vs b64": vector_differences(stored, b64)},
        comparisons={name: compare_runs(runs["b64"], runs[name])
                     for name in ("b16", "mixed", "stored")},
        means={name: {m: {k: _mean(rows, m, k) for k in METRICS} for m in METHODS}
               for name, rows in runs.items()},
        limitations=[
            "AI-written search labels, not reviewed by a person; queries without a relevant "
            "judged job are left out of the means",
            "one machine (Apple silicon, ONNX via FastEmbed); other CPUs may round differently",
            "the copy is the development database on the day of the run, not the 7B snapshot",
        ],
    )  # fmt: skip
    print(save(report, markdown(report)))


def _mean(rows: list[dict[str, Any]], method: str, metric: str) -> float | None:
    values = [r["metrics"][method][metric] for r in rows if r["scored"]]
    values = [v for v in values if v is not None]
    return round(sum(values) / len(values), 4) if values else None


if __name__ == "__main__":
    main()
