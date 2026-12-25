"""Shared by every eval: stamp a result with the commit and time, and save it.

Files go to evals/results/<suite>_<YYYYMMDD_HHMMSS>_<commit>.{json,md}.
A result run on uncommitted code is marked "-dirty" in the commit field,
because its number can't be reproduced from that commit alone.
"""

import hashlib
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from jobmatch_ai.db.models import Job, Source

RESULTS_DIR = Path("evals/results")

# Checkpoints of finished evaluations, by the SHA-256 of their bytes: the raw record that the
# saved scores come from. A run never writes to one, so new runs need a new checkpoint.
CLOSED_CHECKPOINTS = {
    "e40e22b52b96e4576ce8ea3a9829fa1cd2cc8683a8644c10b419185548cfcc3f":
        "the Phase 7C agent benchmark runs (closed 2026-12-25)",
    "4f54470c58f4f02c8ed2011701baa06e89dff58bb6c45d8c5267dbd0cacb2906":
        "the Phase 7C extraction answers (closed 2026-12-25)",
}  # fmt: skip


def refuse_closed(path: Path) -> None:
    """Stop before anything is appended to the checkpoint of a finished evaluation."""
    if path.exists() and (what := CLOSED_CHECKPOINTS.get(_file_sha(path))):
        raise SystemExit(f"{path} holds {what}; it is never written again. New runs go to a "
                         "new checkpoint (docs/evals.md, 'Evaluator fixes after 7C').")  # fmt: skip


def _file_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _git(*args: str) -> str:
    result = subprocess.run(["git", *args], capture_output=True, text=True, check=False)
    return result.stdout.strip()


def git_commit() -> str:
    commit = _git("rev-parse", "--short", "HEAD") or "unknown"
    # Ignore evals/ itself: saving results must not mark the run as dirty.
    dirty = _git("status", "--porcelain", "--", "src", "pyproject.toml", "uv.lock")
    return f"{commit}-dirty" if dirty else commit


def dataset_version(session: Session) -> str:
    """Short hash of every active job's key and content. Two runs with the same value
    searched exactly the same postings."""
    rows = session.execute(
        select(Source.name, Job.external_id, Job.description)
        .join(Source, Source.id == Job.source_id)
        .where(Job.status == "active")
        .order_by(Source.name, Job.external_id)
    )
    digest = hashlib.sha256()
    for row in rows:
        digest.update("\x1f".join(row).encode())
    return digest.hexdigest()[:12]


def stamp(suite: str, **fields: Any) -> dict[str, Any]:
    return {
        "suite": suite,
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "commit": git_commit(),
        **fields,
    }


def working_tree_clean() -> bool:
    """No uncommitted change in the code or dependencies that a result depends on."""
    return not _git("status", "--porcelain", "--", "src", "pyproject.toml", "uv.lock")


def save(report: dict[str, Any], markdown: str, directory: Path | None = None) -> Path:
    """Write the JSON and Markdown versions; return the path stem. Never overwrites: a second
    result in the same second gets a numbered name."""
    directory = directory or RESULTS_DIR
    directory.mkdir(parents=True, exist_ok=True)
    generated = datetime.fromisoformat(report["generated_at"])
    base = f"{report['suite']}_{generated:%Y%m%d_%H%M%S}_{report['commit']}"
    stem, number = directory / base, 1
    while stem.with_suffix(".json").exists():
        number += 1
        stem = directory / f"{base}_{number}"
    stem.with_suffix(".json").write_text(json.dumps(report, indent=2, default=str) + "\n")
    stem.with_suffix(".md").write_text(markdown)
    return stem


def table(headers: list[str], rows: list[list[Any]]) -> list[str]:
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]
    return lines


def fmt(value: float | None, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value:.{digits}f}"


RESULT_FORMAT = "result-v1"


def envelope(
    suite: str,
    *,
    experiment: str,
    datasets: list[dict[str, Any]],
    corpus: dict[str, Any] | None,
    configuration: dict[str, Any],
    counts: dict[str, int],
    metric_definitions: dict[str, str],
    aggregate: dict[str, Any],
    examples: list[dict[str, Any]],
    label_provenance: list[str],
    limitations: list[str],
    latency_ms: dict[str, Any] | None = None,
    usage: dict[str, Any] | None = None,
    seed: int | None = None,
    **extra: Any,
) -> dict[str, Any]:
    """The common result shape (docs/evals.md). `counts` has examples, scored, excluded and
    failed. Values that weren't measured are None, never 0."""
    missing = {"examples", "scored", "excluded", "failed"} - counts.keys()
    if missing:
        raise ValueError(f"counts lack {sorted(missing)}")
    return stamp(
        suite,
        format=RESULT_FORMAT,
        experiment=experiment,
        working_tree_clean=working_tree_clean(),
        seed=seed,
        datasets=datasets,
        corpus=corpus,
        configuration=configuration,
        counts=counts,
        metric_definitions=metric_definitions,
        aggregate=aggregate,
        latency_ms=latency_ms,
        usage=usage,
        label_provenance=label_provenance,
        limitations=limitations,
        examples=examples,
        **extra,
    )


def envelope_markdown(result: dict[str, Any]) -> str:
    """A readable report for any result in the common shape."""
    corpus = result["corpus"] or {}
    aggregate = result["aggregate"]
    if isinstance(aggregate, dict):
        aggregate = {k: v for k, v in aggregate.items() if not k.endswith("_rows")}
    lines = [
        f"# {result['suite']}: {result['experiment']}",
        "",
        f"{result['generated_at']}, commit `{result['commit']}` "
        f"({'clean' if result['working_tree_clean'] else 'uncommitted changes'}), "
        f"corpus `{corpus.get('id', 'not recorded')}`, seed {result['seed']}.",
        "",
        "Datasets: " + ", ".join(f"`{d['name']}@{d.get('version')}`" for d in result["datasets"]),
        "",
        "Counts: " + ", ".join(f"{k} {v}" for k, v in result["counts"].items()),
        "",
        "## Results",
        "",
        "```json",
        json.dumps(aggregate, indent=1, default=str),
        "```",
        "",
        "Per-unit rows (keys ending in `_rows`) are only in the JSON file.",
        "",
        "## Metric definitions",
        "",
        *(f"- **{name}**: {text}" for name, text in result["metric_definitions"].items()),
        "",
        "## Where the labels come from",
        "",
        *(f"- {line}" for line in result["label_provenance"]),
        "",
        "## Limitations",
        "",
        *(f"- {line}" for line in result["limitations"]),
    ]
    if result.get("latency_ms"):
        lines += ["", f"Latency (ms): {result['latency_ms']}"]
    if result.get("usage"):
        lines += ["", f"Usage: {result['usage']}"]
    return "\n".join(lines) + "\n"
