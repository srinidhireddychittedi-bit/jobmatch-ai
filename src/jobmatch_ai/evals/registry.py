"""The dataset registry: what each evaluation dataset is for, and checks that keep it so.

    uv run python -m jobmatch_ai.evals.registry check        # versions and overlaps
    uv run python -m jobmatch_ai.evals.registry bump NAME    # register a deliberate change

evals/data/registry.json lists every dataset with its purpose, who made its labels, what it
was exposed to and its limits. A dataset's version is the start of its file's SHA-256, so an
edited file no longer matches its entry until someone registers the change on purpose; an
older version comes back from Git and is recognised by the same hash.

Leakage checks: a final-evaluation set shares no posting with a development or tuning set,
and any known overlap with other sets (titles of reserved postings graded for search) must not
grow beyond what the registry documents.
"""

import argparse
import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

REGISTRY_PATH = Path("evals/data/registry.json")

PURPOSES = ("development", "tuning", "preliminary_evaluation", "final_evaluation", "regression")
LABEL_SOURCES = {
    "none": "no labels (inputs only)",
    "ai": "AI-generated labels",
    "automated_review": "automated review labels (same AI assistant, with quotes)",
    "independent_model": "judgements by a model that didn't build the system",
    "human": "labels reviewed by a person",
}
SUBJECTS = (
    "queries", "real_postings", "synthetic_profiles", "simulated_interactions",
    "real_consented_interactions", "skill_names",
)  # fmt: skip
TUNING_PURPOSES = {"development", "tuning"}


class DatasetError(Exception):
    """A dataset is missing, changed without being registered, or used for a forbidden task."""


@dataclass
class Dataset:
    name: str
    path: str | None
    purpose: str
    labels_by: str
    subjects: str
    size: str
    origin: str
    exposure: list[str]
    limitations: list[str]
    version: str | None = None
    defined_in: str | None = None
    restricted_uses: list[str] = field(default_factory=list)
    known_overlaps: dict[str, int] = field(default_factory=dict)


def load(path: Path = REGISTRY_PATH) -> dict[str, Dataset]:
    entries = json.loads(path.read_text())["datasets"]
    datasets = {entry["name"]: Dataset(**entry) for entry in entries}
    for item in datasets.values():
        if item.purpose not in PURPOSES:
            raise DatasetError(f"{item.name}: unknown purpose {item.purpose!r}")
        if item.labels_by not in LABEL_SOURCES:
            raise DatasetError(f"{item.name}: unknown label source {item.labels_by!r}")
        if item.subjects not in SUBJECTS:
            raise DatasetError(f"{item.name}: unknown subjects {item.subjects!r}")
    return datasets


def checksum(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


def verify(datasets: dict[str, Dataset], root: Path = Path()) -> list[str]:
    """Problems: missing files and files that changed since they were registered."""
    problems = []
    for item in datasets.values():
        if item.path is None:
            continue
        file = root / item.path
        if not file.exists():
            problems.append(f"{item.name}: {item.path} is missing")
        elif checksum(file) != item.version:
            problems.append(
                f"{item.name}: file version {checksum(file)} isn't the registered {item.version}"
            )
    return problems


def require(datasets: dict[str, Dataset], spec: str, root: Path = Path()) -> Dataset:
    """`name` or `name@version`: the dataset, if its file is the version asked for."""
    name, _, wanted = spec.partition("@")
    if name not in datasets:
        raise DatasetError(f"unknown dataset {name!r}; known: {', '.join(sorted(datasets))}")
    item = datasets[name]
    if item.path is None:
        return item
    actual = checksum(root / item.path)
    if wanted and actual != wanted:
        raise DatasetError(
            f"{name}: the file is version {actual}, not {wanted}. Check out the commit that "
            "has that version, or drop @version."
        )
    if actual != item.version:
        raise DatasetError(f"{name}: changed without being registered (run `registry bump`)")
    return item


def check_use(item: Dataset, use: str) -> None:
    """Refuse, e.g., the reserved extraction postings for vocabulary or prompt work."""
    if use in item.restricted_uses:
        raise DatasetError(f"{item.name} is reserved: it may not be used for {use}")


def posting_keys(path: Path) -> set[str]:
    """Every "source:external_id" a dataset file names. Empty for files without postings."""
    if path.suffix != ".json":
        return set()
    content: Any = json.loads(path.read_text())
    keys: set[str] = set()
    for part in ("postings", "labels", "jobs"):
        value = content.get(part) if isinstance(content, dict) else None
        if isinstance(value, list):
            keys |= {v["key"] if isinstance(v, dict) else v for v in value}
        elif isinstance(value, dict):
            for key, inner in value.items():
                if ":" in key:
                    keys.add(key)
                elif isinstance(inner, dict):  # query or profile -> {posting key: label}
                    keys |= {k for k in inner if ":" in k}
    return {key for key in keys if isinstance(key, str) and ":" in key}


def overlaps(datasets: dict[str, Dataset], root: Path = Path()) -> list[str]:
    """Leakage problems between final-evaluation sets and every other set."""
    keys = {item.name: posting_keys(root / item.path) for item in datasets.values() if item.path}
    problems = []
    for final in (d for d in datasets.values() if d.purpose == "final_evaluation"):
        for other in datasets.values():
            if other.name == final.name or other.name not in keys:
                continue
            shared = len(keys[final.name] & keys[other.name])
            allowed = final.known_overlaps.get(other.name, 0)
            if other.purpose in TUNING_PURPOSES and shared:
                problems.append(f"{final.name} shares {shared} postings with {other.name}")
            elif shared > allowed:
                problems.append(
                    f"{final.name} shares {shared} postings with {other.name}; "
                    f"the registry documents {allowed}"
                )
    return problems


def bump(name: str, path: Path = REGISTRY_PATH) -> tuple[str | None, str]:
    content = json.loads(path.read_text())
    entry = next((e for e in content["datasets"] if e["name"] == name), None)
    if entry is None or entry.get("path") is None:
        raise DatasetError(f"{name}: no such file-based dataset")
    old, entry["version"] = entry.get("version"), checksum(Path(entry["path"]))
    path.write_text(json.dumps(content, indent=1, ensure_ascii=False) + "\n")
    return old, entry["version"]


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m jobmatch_ai.evals.registry")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="versions and overlaps")
    commands.add_parser("list", help="every dataset and its purpose")
    bumper = commands.add_parser("bump", help="register a deliberate change to a dataset")
    bumper.add_argument("name")
    args = parser.parse_args()
    if args.command == "bump":
        old, new = bump(args.name)
        print(f"{args.name}: {old} -> {new}")
        return
    datasets = load()
    if args.command == "list":
        for item in datasets.values():
            print(f"{item.name:42} {item.purpose:24} {item.labels_by:17} {item.size}")
        return
    problems = verify(datasets) + overlaps(datasets)
    print("\n".join(problems) or "all datasets match the registry; no leakage found")
    if problems:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
