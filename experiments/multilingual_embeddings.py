"""Compare the production embedding model with a multilingual one. Nothing is adopted.

    uv run python experiments/multilingual_embeddings.py
    uv run python experiments/multilingual_embeddings.py --unjudged pool.txt

Both models embed the same stored jobs and answer the same queries, scored with the same
relevance labels. The new vectors stay in memory: the database is only read. Each
model runs in its own process so that its memory use can be measured.

The first run downloads the multilingual model (about 135 MB).
"""

import argparse
import json
import multiprocessing
import os
import random
import re
import resource
import statistics
import sys
import time
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from jobmatch_ai.db.models import Company, Job, JobEmbedding, Source
from jobmatch_ai.db.session import get_engine
from jobmatch_ai.evals import results
from jobmatch_ai.evals.metrics import (
    mean,
    ndcg_at_k,
    paired_bootstrap,
    recall_at_k,
    reciprocal_rank,
)
from jobmatch_ai.evals.search_eval import LABELS_PATH, QUERIES_PATH
from jobmatch_ai.ingest.enrich import embedding_text
from jobmatch_ai.llm.embeddings import BGE_QUERY_PREFIX
from jobmatch_ai.search.filters import SearchFilters, filter_conditions
from jobmatch_ai.search.retrieval import (
    CANDIDATES_PER_RETRIEVER,
    fulltext_ids,
    reciprocal_rank_fusion,
)

EXTRA_LABELS_PATH = Path("evals/data/search_labels_multilingual_extra.json")
K = 10
TIMING_ROUNDS = 5
COST_ROUNDS = 3
COST_SAMPLE = 12  # time every 12th document, about 100 of them
GERMAN_QUERIES = {"q23", "q38", "q40", "q42", "q44"}
# The same test as in docs/search.md: more common German than common English words.
GERMAN_WORDS = {
    "und",
    "der",
    "die",
    "das",
    "mit",
    "für",
    "wir",
    "sie",
    "auf",
    "ist",
    "von",
    "zu",
    "den",
}
ENGLISH_WORDS = {"and", "the", "with", "for", "we", "you", "is", "of", "to", "our", "in"}


@dataclass
class Model:
    name: str
    query_prefix: str
    document_prefix: str
    pooling: str
    weights: str
    repository: str
    revision: str | None
    model_file: str


MODELS = [
    Model(
        name="BAAI/bge-small-en-v1.5",
        query_prefix=BGE_QUERY_PREFIX,
        document_prefix="",
        pooling="first token (CLS)",
        weights="FastEmbed's optimised ONNX file, as in production",
        repository="Qdrant/bge-small-en-v1.5-onnx-Q",
        revision=None,
        model_file="model_optimized.onnx",
    ),
    # Prefixes and mean pooling: https://huggingface.co/intfloat/multilingual-e5-small
    Model(
        name="intfloat/multilingual-e5-small",
        query_prefix="query: ",
        document_prefix="passage: ",
        pooling="mean of all tokens",
        weights="the authors' int8 ONNX file, not full precision",
        repository="intfloat/multilingual-e5-small",
        revision="614241f622f53c4eeff9890bdc4f31cfecc418b3",
        model_file="onnx/model_qint8_avx512_vnni.onnx",
    ),
]


def peak_memory_mb() -> float:
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / (1 << 20 if sys.platform == "darwin" else 1 << 10)


def load(model: Model) -> tuple[Any, Path]:
    from fastembed import TextEmbedding

    if model.revision is None:
        encoder = TextEmbedding(model.name)
        return encoder, Path(encoder.model._model_dir)  # type: ignore[attr-defined]

    from fastembed.common.model_description import ModelSource, PoolingType
    from huggingface_hub import snapshot_download

    folder = snapshot_download(
        model.repository,
        revision=model.revision,
        allow_patterns=[model.model_file, "tokenizer*.json", "special_tokens_map.json",
                        "config.json"],
        token=False,
    )  # fmt: skip
    TextEmbedding.add_custom_model(
        model=model.name,
        pooling=PoolingType.MEAN,
        normalization=True,
        sources=ModelSource(hf=model.repository),
        dim=384,
        model_file=model.model_file,
    )
    return TextEmbedding(model.name, specific_model_path=folder), Path(folder)


def run_model(model: Model, documents: list[str], queries: list[str]) -> dict[str, Any]:
    """Runs in a child process. One text at a time, so both models get identical treatment
    (an int8 model's output can also shift slightly with what else is in the batch)."""
    import_only = peak_memory_mb()
    started = time.perf_counter()
    encoder, folder = load(model)
    next(iter(encoder.embed(["warm-up"])))
    load_seconds = time.perf_counter() - started
    loaded = peak_memory_mb()

    query_texts = [model.query_prefix + query for query in queries]
    query_vectors = np.array([next(iter(encoder.embed([text]))) for text in query_texts])
    milliseconds = []
    for _ in range(TIMING_ROUNDS):
        for query in query_texts:
            started = time.perf_counter()
            next(iter(encoder.embed([query])))
            milliseconds.append((time.perf_counter() - started) * 1000)
    after_queries = peak_memory_mb()

    prefixed = [model.document_prefix + document for document in documents]
    started = time.perf_counter()
    vectors = np.array(list(encoder.embed(prefixed, batch_size=1)))
    document_seconds = time.perf_counter() - started

    tokenizer = encoder.model.tokenizer
    lengths = [len(tokenizer.encode(document).ids) for document in prefixed]
    milliseconds.sort()
    return {
        "documents": vectors,
        "queries": query_vectors,
        "cost": {
            "load_seconds": round(load_seconds, 2),
            "query_ms_median": round(statistics.median(milliseconds), 2),
            "query_ms_p95": round(milliseconds[int(0.95 * len(milliseconds)) - 1], 2),
            "document_ms_mean": round(1000 * document_seconds / len(documents), 1),
            "memory_mb_before_load": round(import_only),
            "memory_mb_loaded": round(loaded),
            "memory_mb_after_queries": round(after_queries),
            "memory_mb_peak": round(peak_memory_mb()),
            "model_file_mb": round((folder / model.model_file).stat().st_size / 1e6, 1),
            "tokenizer_mb": round((folder / "tokenizer.json").stat().st_size / 1e6, 1),
            "dimensions": vectors.shape[1],
            "mean_document_tokens": round(statistics.mean(lengths)),
            "documents_at_token_limit": sum(length >= 512 for length in lengths),
        },
    }


def measure_cost(documents: list[str], queries: list[str]) -> dict[str, dict[str, Any]]:
    """Median of a few rounds. The models take turns, so other work on the machine
    slows both of them instead of whichever one happened to be running."""
    rounds: dict[str, list[dict[str, Any]]] = {model.name: [] for model in MODELS}
    context = multiprocessing.get_context("spawn")
    for _ in range(COST_ROUNDS):
        for model in MODELS:
            with context.Pool(1) as pool:
                output = pool.apply(run_model, (model, documents[::COST_SAMPLE], queries))
            cost = output["cost"]
            cost["machine_load_average"] = round(os.getloadavg()[0], 1)
            rounds[model.name].append(cost)
    return {
        name: {key: round(statistics.median(cost[key] for cost in costs), 2) for key in costs[0]}
        for name, costs in rounds.items()
    }


def is_german(description: str) -> bool:
    words = re.findall(r"\w+", description.lower())
    return sum(w in GERMAN_WORDS for w in words) > sum(w in ENGLISH_WORDS for w in words)


def score(ranked: list[int], grades: dict[int, int], german: set[int]) -> dict[str, Any]:
    top = ranked[:K]
    relevant = {job_id for job_id, grade in grades.items() if grade >= 1}
    return {
        "ndcg@10": ndcg_at_k(ranked, grades, K),
        "recall@10": recall_at_k(ranked, grades, K),
        "mrr": reciprocal_rank(top, grades, min_grade=2),
        # NDCG after dropping results nobody graded, instead of counting them as wrong.
        "ndcg@10_judged_only": ndcg_at_k([j for j in ranked if j in grades], grades, K),
        "unjudged": sum(job_id not in grades for job_id in top),
        "german_found": len(relevant & german & set(top)),
        "german_relevant": len(relevant & german),
        "other_found": len((relevant - german) & set(top)),
        "other_relevant": len(relevant - german),
    }


METRICS = ("ndcg@10", "recall@10", "mrr", "ndcg@10_judged_only")


def summarise(
    queries: list[dict[str, str]],
    rankings: dict[str, dict[str, list[int]]],
    grades: dict[str, dict[int, int]],
    german: set[int],
) -> dict[str, Any]:
    scores = {
        system: {q["id"]: score(by_query[q["id"]], grades[q["id"]], german) for q in queries}
        for system, by_query in rankings.items()
    }
    scored = [q for q in queries if any(grade >= 1 for grade in grades[q["id"]].values())]
    groups = {
        "all": [q["id"] for q in scored],
        "English queries": [q["id"] for q in scored if q["id"] not in GERMAN_QUERIES],
        "German queries": [q["id"] for q in scored if q["id"] in GERMAN_QUERIES],
        "English half of the pairs": [q["id"] for q in scored if q["kind"] == "pair_en"],
        "German half of the pairs": [q["id"] for q in scored if q["kind"] == "pair_de"],
    }
    summary: dict[str, Any] = {}
    for group, ids in groups.items():
        summary[group] = {"queries": len(ids)}
        for system in rankings:
            rows = [scores[system][query_id] for query_id in ids]
            summary[group][system] = {
                **{metric: mean([row[metric] for row in rows]) for metric in METRICS},
                **{
                    count: sum(row[count] for row in rows)
                    for count in (
                        "unjudged",
                        "german_found",
                        "german_relevant",
                        "other_found",
                        "other_relevant",
                    )
                },
            }
    names = [model.name for model in MODELS]
    differences = {}
    for mode in ("vector", "hybrid"):
        for group in ("all", "English queries", "German queries"):
            new, old = (
                [scores[f"{mode} {name}"][i]["ndcg@10"] for i in groups[group]]
                for name in (names[1], names[0])
            )
            difference, low, high = paired_bootstrap(new, old)
            differences[f"{mode}, {group}"] = {"diff": difference, "ci95": [low, high]}
    return {"summary": summary, "ndcg_differences": differences, "per_query": scores}


def to_markdown(report: dict[str, Any]) -> str:
    short = {model.name: model.name.split("/")[1] for model in MODELS}

    def label(system: str) -> str:
        mode, name = system.split(" ", 1)
        return f"{mode}, {short[name]}"

    lines = [
        f"# Multilingual embedding experiment: {report['generated_at']}",
        "",
        f"Commit `{report['commit']}`. {report['dataset']['jobs']} searchable jobs "
        f"({report['dataset']['german_jobs']} German), {report['dataset']['queries']} queries. "
        "Nothing was written to the database. **All relevance labels were made by an AI "
        "assistant; none were reviewed by a human.**",
        "",
        "## Cost",
        "",
    ]
    costs = report["cost"]
    lines += results.table(
        ["", *[short[name] for name in costs]],
        [[key, *[cost[key] for cost in costs.values()]] for key in next(iter(costs.values()))],
    )
    for name, part in report["label_sets"].items():
        lines += ["", f"## Scores: {name}", ""]
        lines += results.table(
            ["Queries", "System", "NDCG@10", "Recall@10", "MRR", "NDCG@10, graded results only",
             "Ungraded in top 10s", "Relevant German jobs found", "Other relevant jobs found"],
            [
                [
                    f"{group} ({values['queries']})",
                    label(system),
                    *[results.fmt(row[metric]) for metric in METRICS],
                    row["unjudged"],
                    f"{row['german_found']}/{row['german_relevant']}",
                    f"{row['other_found']}/{row['other_relevant']}",
                ]
                for group, values in part["summary"].items()
                for system, row in values.items()
                if system != "queries"
            ],
        )  # fmt: skip
        lines += ["", "NDCG@10, multilingual minus current (95% paired bootstrap):", ""]
        lines += results.table(
            ["Comparison", "Difference", "95% interval"],
            [
                [name, results.fmt(d["diff"]), " to ".join(results.fmt(x) for x in d["ci95"])]
                for name, d in part["ndcg_differences"].items()
            ],
        )
    lines += ["", "## Limits", "", *[f"- {limit}" for limit in report["limitations"]]]
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--unjudged", type=Path, help="list ungraded top results here and stop")
    args = parser.parse_args()

    queries = json.loads(QUERIES_PATH.read_text())["queries"]
    with Session(get_engine()) as session:
        session.execute(text("SET TRANSACTION READ ONLY"))
        conditions = filter_conditions(SearchFilters(), datetime.now(UTC))
        jobs = session.execute(
            select(Job.id, Source.name, Job.external_id, Job.title, Company.name, Job.location,
                   Job.description, JobEmbedding.embedding)
            .join(Source, Source.id == Job.source_id)
            .join(JobEmbedding, JobEmbedding.job_id == Job.id)
            .outerjoin(Company, Company.id == Job.company_id)
            .where(JobEmbedding.model_name == MODELS[0].name, *conditions)
            .order_by(Job.id)
        ).all()  # fmt: skip
        fulltext = {
            q["id"]: fulltext_ids(session, q["text"], conditions, CANDIDATES_PER_RETRIEVER)
            for q in queries
        }
        session.rollback()

    ids = [job[0] for job in jobs]
    key_of = {job[0]: f"{job[1]}:{job[2]}" for job in jobs}
    german = {job[0] for job in jobs if is_german(job[6])}
    documents = [embedding_text(job[3], job[4] or "", job[5], job[6]) for job in jobs]

    rankings: dict[str, dict[str, list[int]]] = {}
    token_counts = {}
    context = multiprocessing.get_context("spawn")
    for model in MODELS:
        with context.Pool(1) as pool:
            output = pool.apply(run_model, (model, documents, [q["text"] for q in queries]))
        token_counts[model.name] = {
            key: output["cost"][key] for key in ("mean_document_tokens", "documents_at_token_limit")
        }
        if model is MODELS[0]:
            stored = np.array([np.asarray(job[7]) for job in jobs])
            agreement = float((stored * output["documents"]).sum(axis=1).min())
        similarity = output["queries"] @ output["documents"].T
        for query, row in zip(queries, similarity, strict=True):
            order = sorted(range(len(ids)), key=lambda i: (-row[i], ids[i]))
            nearest = [ids[i] for i in order[:CANDIDATES_PER_RETRIEVER]]
            fused = reciprocal_rank_fusion(fulltext[query["id"]], nearest)
            rankings.setdefault(f"vector {model.name}", {})[query["id"]] = nearest
            rankings.setdefault(f"hybrid {model.name}", {})[query["id"]] = [
                candidate.job_id for candidate in fused
            ]

    id_of = {key: job_id for job_id, key in key_of.items()}
    labels = json.loads(LABELS_PATH.read_text())["labels"]
    original = {
        q["id"]: {id_of[k]: g for k, g in labels.get(q["id"], {}).items() if k in id_of}
        for q in queries
    }

    if args.unjudged:
        info = {job[0]: f"{job[3][:80]} [{(job[4] or '')[:25]}]" for job in jobs}
        blocks = []
        for query in queries:
            found = {j for system in rankings.values() for j in system[query["id"]][:K]}
            missing = sorted(found - original[query["id"]].keys())
            random.Random(query["id"]).shuffle(missing)
            blocks.append(f"\n## {query['id']} {query['text']}")
            blocks += [f"{key_of[j]}\t{info[j]}" for j in missing]
        args.unjudged.write_text("\n".join(blocks) + "\n")
        return

    label_sets = {"original labels": summarise(queries, rankings, original, german)}
    if EXTRA_LABELS_PATH.exists():
        extra = json.loads(EXTRA_LABELS_PATH.read_text())["labels"]
        extended = {
            query_id: {
                **grades,
                **{id_of[k]: g for k, g in extra.get(query_id, {}).items() if k in id_of},
            }
            for query_id, grades in original.items()
        }
        label_sets["original labels plus the newly graded results"] = summarise(
            queries, rankings, extended, german
        )

    costs = measure_cost(documents, [q["text"] for q in queries])
    for name, counts in token_counts.items():
        costs[name].update(counts)  # from every document, not only the sample

    report = results.stamp(
        "embedding_comparison",
        models=[asdict(model) for model in MODELS],
        dataset={
            "jobs": len(jobs),
            "german_jobs": len(german),
            "queries": len(queries),
            "queries_file": str(QUERIES_PATH),
            "labels_file": str(LABELS_PATH),
            "extra_labels_file": str(EXTRA_LABELS_PATH),
            "labels_by": "ai",
            "human_reviewed_labels": 0,
        },
        method="exact cosine search over the same 2,000-character job texts; hybrid uses the "
        "production full-text search and rank fusion (k=60, 100 candidates each)",
        lowest_similarity_to_stored_production_vectors=round(agreement, 6),
        cost=costs,
        label_sets=label_sets,
        limitations=[
            "Every relevance label was made by an AI assistant, mostly from job titles. No "
            "human has reviewed any of them.",
            "The original labels were pooled from systems that use the current model, so "
            "they favour it. The second table adds grades for the new model's results. Those "
            "were not graded blind: only the new model found them.",
            "Grading one model's extra finds also adds relevant jobs that the other missed, so "
            "the second table is not neutral either.",
            "The multilingual model ran from an int8 file built for another processor type. "
            "Full precision could score differently and would use more disk and memory.",
            "Only 5 queries are German, and 4 of them share their needs with English queries.",
            "Full-text search uses English word stemming in both hybrid systems.",
            "Speed and memory were measured on one Apple M3 laptop, one text at a time, with other "
            "programs running. Compare the models with each other, not with other machines.",
        ],
    )
    print("saved", results.save(report, to_markdown(report)))


if __name__ == "__main__":
    main()
