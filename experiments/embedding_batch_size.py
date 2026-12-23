"""Embedding batch size: peak memory, time and identical vectors (JOBMATCH_EMBEDDING_BATCH_SIZE).

    python experiments/embedding_batch_size.py --commit <sha> [--texts 64] [--repeats 3]

Each batch size runs in a fresh child process, so one size's memory can't hide another's. The
texts are synthetic: the demonstration postings (src/jobmatch_ai/demo/dataset.json), each
padded with other postings to the 2,000 characters ingestion embeds at most, as long real
descriptions are. 64 is how the sync embedded before (64 texts per call, FastEmbed's own
batch of 256 never reached); 16 is the new default. Peak memory is the child's maximum resident
set size, model included. Results go to evals/results/embedding_batch_<time>_<commit>.
"""

import argparse
import json
import math
import os
import platform
import resource
import statistics
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SIZES = [64, 32, 16, 8]


def texts(count: int) -> list[str]:
    from jobmatch_ai.demo.seed import load_dataset
    from jobmatch_ai.ingest.enrich import EMBEDDING_TEXT_CHARS, embedding_text

    jobs = list(load_dataset()["jobs"].values())
    out = []
    for i in range(count):
        job = jobs[i % len(jobs)]
        body = " ".join(jobs[(i + k) % len(jobs)]["description"] for k in range(12))
        text = embedding_text(job["title"], job["company"], job["location"], body)
        out.append(text[:EMBEDDING_TEXT_CHARS])
    return out


def peak_mb() -> float:
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / 1024 / 1024 if sys.platform == "darwin" else peak / 1024  # bytes vs KiB


def child(batch: int, count: int, repeats: int) -> dict[str, Any]:
    from jobmatch_ai.llm.embeddings import FastEmbedEmbedder

    items = texts(count)
    embedder = FastEmbedEmbedder(batch_size=batch)
    started = time.perf_counter()
    embedder.embed_documents(["load the model"])
    load_s = time.perf_counter() - started
    after_load = peak_mb()
    seconds, vectors = [], []
    for _ in range(repeats):
        started = time.perf_counter()
        vectors = embedder.embed_documents(items)
        seconds.append(time.perf_counter() - started)
    return {"batch_size": batch, "load_s": round(load_s, 2),
            "peak_after_load_mb": round(after_load, 1), "peak_mb": round(peak_mb(), 1),
            "embed_s": [round(s, 3) for s in seconds],
            "embed_median_s": round(statistics.median(seconds), 3),
            "vectors": vectors}  # fmt: skip


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


def neighbours(vectors: list[list[float]], k: int = 5) -> list[list[int]]:
    """For each text, the k most similar other texts, most similar first."""
    return [
        sorted((j for j in range(len(vectors)) if j != i),
               key=lambda j: -cosine(vectors[i], vectors[j]))[:k]
        for i in range(len(vectors))
    ]  # fmt: skip


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--commit", required=True)
    parser.add_argument("--texts", type=int, default=64)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--child", type=int, help=argparse.SUPPRESS)
    parser.add_argument("--out", type=Path, default=Path("evals/results"))
    args = parser.parse_args()
    if args.child:
        print(json.dumps(child(args.child, args.texts, args.repeats)))
        return 0

    from jobmatch_ai.demo.seed import dataset_version
    from jobmatch_ai.evals.results import save, table

    runs = {}
    for size in SIZES:
        output = subprocess.run(
            [sys.executable, __file__, "--commit", args.commit, "--child", str(size),
             "--texts", str(args.texts), "--repeats", str(args.repeats)],
            capture_output=True, text=True, check=True,
        ).stdout  # fmt: skip
        runs[size] = json.loads(output.strip().splitlines()[-1])
    base = runs[64]["vectors"]
    base_neighbours = neighbours(base)
    rows = []
    for size in SIZES:
        run = runs[size]
        pairs = list(zip(run["vectors"], base, strict=True))
        diffs = [abs(x - y) for a, b in pairs for x, y in zip(a, b, strict=True)]
        run["max_abs_diff_vs_64"] = max(diffs)
        run["min_cosine_vs_64"] = min(cosine(a, b) for a, b in pairs)
        # Does the tiny difference change any ranking? Same top 5 neighbours, same order.
        same = sum(a == b for a, b in zip(neighbours(run["vectors"]), base_neighbours, strict=True))
        run["same_top5_neighbours_vs_64"] = f"{same}/{len(base)}"
        rows.append([size, run["peak_mb"], run["peak_after_load_mb"],
                     round(run["peak_mb"] - run["peak_after_load_mb"], 1),
                     run["embed_median_s"], f"{run['max_abs_diff_vs_64']:.2e}",
                     f"{run['min_cosine_vs_64']:.6f}",
                     run["same_top5_neighbours_vs_64"]])  # fmt: skip
    for run in runs.values():
        del run["vectors"]
    # Not results.stamp(): the production image, where this runs, has no git.
    report = dict(
        suite="embedding_batch",
        generated_at=datetime.now(UTC).isoformat(timespec="seconds"),
        commit=args.commit,
        texts=args.texts, repeats=args.repeats, text_chars=2000,
        data=f"synthetic: {dataset_version()}", model="BAAI/bge-small-en-v1.5",
        machine={"platform": platform.platform(), "python": platform.python_version(),
                 "cpus": os.cpu_count()},
        runs=[runs[s] for s in SIZES],
    )  # fmt: skip
    lines = [f"# Embedding batch size ({report['generated_at']}, {args.commit})", "",
             f"{args.texts} synthetic texts of 2,000 characters, {args.repeats} repeats, "
             f"one fresh process per size; {report['machine']}.", "",
             *table(["batch", "peak MB", "after model load MB", "added by embedding MB",
                     "median s", "max |diff| vs 64", "min cosine vs 64",
                     "same top-5 neighbours as 64"], rows), ""]  # fmt: skip
    print("\n".join(lines))
    print(save(report, "\n".join(lines) + "\n", args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
