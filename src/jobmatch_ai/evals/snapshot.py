"""Which corpus and feature state an experiment ran on, and whether it is still the same.

    uv run python -m jobmatch_ai.evals.snapshot save            # writes evals/snapshots/<id>.json
    uv run python -m jobmatch_ai.evals.snapshot diff A B        # what changed between two
    uv run python -m jobmatch_ai.evals.snapshot freeze          # also keep the feature values

The job database changes whenever ingestion or the extraction backfill runs, so two runs a week
apart may compare different corpora. A snapshot records, per visible active job, its key, a
hash of its text, a hash of its extraction and whether it has an embedding, plus the embedding
model, the skill vocabulary version and the ranking weights. No posting text and no personal
data: keys are the sources' public ids.

Two ids come out of it:
  corpus    the jobs and their text. Same corpus = the same documents could be found.
  features  extraction, embeddings, vocabulary and weights on top of the corpus.

A before/after comparison of extraction coverage should keep the corpus id fixed and let only
the features id change. If the corpus id changed too, a difference in scores may come from new
or removed jobs, not from better data about the same jobs.

A snapshot identifies a state. `freeze` also keeps the feature values themselves: per job the
columns extraction writes and the linked skills (names from the vocabulary, never posting text).
`restore_features` puts them back inside the caller's transaction, which the caller rolls back,
so a "before" state can be ranked again after a backfill without touching the live data.
"""

import argparse
import hashlib
import json
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from jobmatch_ai.config import get_settings
from jobmatch_ai.db.models import Job, JobEmbedding, JobSkill, Skill, Source
from jobmatch_ai.ingest.skills import vocabulary_version

SNAPSHOT_DIR = Path("evals/snapshots")
SNAPSHOT_FORMAT = "snapshot-v1"
FEATURES_FORMAT = "features-v1"
# What extraction may change on a job row (ingest/sync.py build_job_values), besides its skills.
FEATURE_COLUMNS = ("location", "remote_type", "seniority", "employment_type", "salary_min",
                   "salary_max", "currency", "extraction_hash")  # fmt: skip


def _digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()[:12]


def capture(session: Session) -> dict[str, Any]:
    settings = get_settings()
    embedded = set(
        session.scalars(
            select(JobEmbedding.job_id).where(JobEmbedding.model_name == settings.embedding_model)
        )
    )
    with_skills = set(session.scalars(select(JobSkill.job_id).distinct()))
    rows = session.execute(
        select(Source.name, Job.external_id, Job.id, Job.content_hash, Job.extraction_hash)
        .join(Source, Source.id == Job.source_id)
        .where(Job.status == "active", Job.duplicate_of_id.is_(None))
        .order_by(Source.name, Job.external_id)
    )
    jobs = {
        f"{source}:{external}": {
            "content": (content or "")[:16],
            "extraction": (extraction or "")[:16],
            "embedded": job_id in embedded,
            "skills": job_id in with_skills,
        }
        for source, external, job_id, content, extraction in rows
    }
    config = {
        "embedding_model": settings.embedding_model,
        "vocabulary_version": vocabulary_version(),
        "ranking_weights": settings.recommendation_weights,
        "rerank_model": settings.rerank_model,
    }
    corpus = _digest({key: job["content"] for key, job in jobs.items()})
    features = _digest(
        {"jobs": {k: [j["extraction"], j["embedded"], j["skills"]] for k, j in jobs.items()},
         "config": config}
    )  # fmt: skip
    return {
        "format": SNAPSHOT_FORMAT,
        "id": f"{corpus}-{features}",
        "corpus": corpus,
        "features": features,
        "config": config,
        "coverage": {
            "jobs": len(jobs),
            "embedded": sum(j["embedded"] for j in jobs.values()),
            "extracted": sum(bool(j["extraction"]) for j in jobs.values()),
            "with_skills": sum(j["skills"] for j in jobs.values()),
        },
        "jobs": jobs,
    }


def save(snapshot: dict[str, Any], directory: Path | None = None) -> Path:
    """Write once: a snapshot with the same id is the same state, so it is never rewritten."""
    directory = directory or SNAPSHOT_DIR
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{snapshot['id']}.json"
    if not path.exists():
        path.write_text(json.dumps(snapshot, indent=0, sort_keys=True) + "\n")
    return path


def load(snapshot_id: str, directory: Path | None = None) -> dict[str, Any]:
    path = (directory or SNAPSHOT_DIR) / f"{snapshot_id}.json"
    if not path.exists():
        raise FileNotFoundError(f"no snapshot {snapshot_id} in {directory}")
    return dict(json.loads(path.read_text()))


def diff(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    old, new = before["jobs"], after["jobs"]
    both = old.keys() & new.keys()
    return {
        "same_corpus": before["corpus"] == after["corpus"],
        "same_features": before["features"] == after["features"],
        "added": len(new.keys() - old.keys()),
        "removed": len(old.keys() - new.keys()),
        "text_changed": sum(old[k]["content"] != new[k]["content"] for k in both),
        "extraction_changed": sum(old[k]["extraction"] != new[k]["extraction"] for k in both),
        "embedding_changed": sum(old[k]["embedded"] != new[k]["embedded"] for k in both),
        "config_changed": sorted(
            name for name in before["config"] if before["config"][name] != after["config"].get(name)
        ),
        "coverage": {"before": before["coverage"], "after": after["coverage"]},
    }


def check(current: dict[str, Any], expected_id: str, *, allow_feature_changes: bool) -> None:
    """Refuse to run on another corpus than the one asked for (or other features, unless the
    experiment is a before/after comparison of features)."""
    corpus, _, features = expected_id.partition("-")
    if current["corpus"] != corpus:
        raise SystemExit(
            f"the corpus is {current['corpus']}, not {corpus}: jobs were added, removed or "
            "changed since that snapshot. Compare `snapshot diff` before reading any score."
        )
    if features and current["features"] != features and not allow_feature_changes:
        raise SystemExit(
            f"the features are {current['features']}, not {features} (extraction, embeddings, "
            "vocabulary or weights changed). Pass --allow-feature-changes for a before/after run."
        )


def capture_features(session: Session) -> dict[str, Any]:
    """The feature values of every visible active job, keyed like the snapshot."""
    snapshot = capture(session)
    skills: dict[int, list[list[Any]]] = {}
    for job_id, name, required in session.execute(
        select(JobSkill.job_id, Skill.name, JobSkill.required).join(Skill).order_by(Skill.name)
    ):
        skills.setdefault(job_id, []).append([name, required])
    rows = session.execute(
        select(Source.name, Job.external_id, Job.id, *(getattr(Job, c) for c in FEATURE_COLUMNS))
        .join(Source, Source.id == Job.source_id)
        .where(Job.status == "active", Job.duplicate_of_id.is_(None))
    )
    jobs = {
        f"{source}:{external}": {**dict(zip(FEATURE_COLUMNS, values, strict=True)),
                                 "skills": skills.get(job_id, [])}
        for source, external, job_id, *values in rows
    }  # fmt: skip
    return {"format": FEATURES_FORMAT, "snapshot": snapshot["id"], "jobs": jobs}


def save_features(state: dict[str, Any], directory: Path | None = None) -> Path:
    directory = directory or SNAPSHOT_DIR
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"features_{state['snapshot']}.json"
    if not path.exists():
        path.write_text(json.dumps(state, indent=0, sort_keys=True) + "\n")
    return path


def load_features(snapshot_id: str, directory: Path | None = None) -> dict[str, Any]:
    path = (directory or SNAPSHOT_DIR) / f"features_{snapshot_id}.json"
    if not path.exists():
        raise FileNotFoundError(f"no frozen features for {snapshot_id}: run `snapshot freeze`")
    return dict(json.loads(path.read_text()))


def restore_features(session: Session, state: dict[str, Any]) -> int:
    """Write the frozen values over the current ones, in the caller's transaction. The corpus
    must be the same; the caller must roll back. Returns how many jobs changed."""
    current = capture(session)
    corpus = state["snapshot"].partition("-")[0]
    if current["corpus"] != corpus:
        raise SystemExit(f"frozen features belong to corpus {corpus}, not {current['corpus']}")
    skill_ids = {name: skill_id for name, skill_id in session.execute(select(Skill.name, Skill.id))}
    ids = {
        f"{source}:{external}": job_id
        for source, external, job_id in session.execute(
            select(Source.name, Job.external_id, Job.id).join(Source, Source.id == Job.source_id)
        )
    }
    now = capture_features(session)["jobs"]
    changed = 0
    for key, frozen in state["jobs"].items():
        if now.get(key) == frozen:
            continue
        job = session.get_one(Job, ids[key])
        for column in FEATURE_COLUMNS:
            setattr(job, column, frozen[column])
        session.execute(delete(JobSkill).where(JobSkill.job_id == job.id))
        session.add_all(
            JobSkill(job_id=job.id, skill_id=skill_ids[name], required=required)
            for name, required in frozen["skills"]
        )
        changed += 1
    session.flush()
    return changed


@contextmanager
def unchanged(session: Session) -> Iterator[dict[str, Any]]:
    """Fails if the corpus or the features change while the block runs (a backfill or an
    ingestion in another process, for example)."""
    before = capture(session)
    yield before
    session.expire_all()
    after = capture(session)
    if after["id"] != before["id"]:
        raise SystemExit(
            f"the data changed during the experiment: {before['id']} -> {after['id']}. "
            "Its results are not saved."
        )


def main() -> None:
    from jobmatch_ai.db.session import get_engine

    parser = argparse.ArgumentParser(prog="python -m jobmatch_ai.evals.snapshot")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("save", help="record the current corpus and features")
    commands.add_parser("freeze", help="save the snapshot and the feature values themselves")
    differ = commands.add_parser("diff", help="compare two saved snapshots")
    differ.add_argument("before")
    differ.add_argument("after")
    args = parser.parse_args()
    if args.command == "diff":
        print(json.dumps(diff(load(args.before), load(args.after)), indent=1))
        return
    with Session(get_engine()) as session:
        snapshot = capture(session)
        print(save(snapshot), snapshot["coverage"])
        if args.command == "freeze":
            print(save_features(capture_features(session)))


if __name__ == "__main__":
    main()
