"""Blind annotation: task pages for people, and a strict import of what they labelled.

    uv run python -m jobmatch_ai.evals.annotate page search --limit 40      # writes evals/review/
    uv run python -m jobmatch_ai.evals.annotate import FILE.json            # after labelling

Kinds of task:
  search      a query and a job: is the job what the query asks for? (0, 1, 2)
  candidate   an invented candidate and a job: does the job suit them? (0, 1, 2)
  extraction  a posting: what does it state? (seniority, workplace, contract, salary)
  skills      a posting and a skill: required, preferred, or not asked for?
  agent       a saved live conversation turn: is the answer correct and supported? (0, 1, 2)

The page shows only the evidence: no system name, no rank, no model output and no earlier
label, in a shuffled order. Any item may be marked uncertain or left unjudged, and labels can
be changed until export. The page runs offline and sends nothing anywhere; it contains job
text, so it is written to evals/review/, which Git ignores.

`import` checks the file against the task page it came from and writes
evals/data/labels_human/<kind>_<annotator>_<date>.json with labels_by "human". It never merges
into an AI label file. Nothing here creates human labels by itself.
"""

import argparse
import hashlib
import json
import random
from datetime import UTC, datetime
from importlib.resources import files
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from jobmatch_ai.db.models import Job, JobSkill, Skill, Source

REVIEW_DIR = Path("evals/review")
HUMAN_DIR = Path("evals/data/labels_human")
TOOL_VERSION = "annotate-v1"
EXCERPT = 3000  # characters of the posting shown; enough to judge, short enough to read

SCALES: dict[str, dict[str, Any]] = {
    "search": {"question": "Is this job what the query asks for?",
               "options": {"0": "not relevant", "1": "related", "2": "clearly what is asked"}},
    "candidate": {"question": "Would this job suit this candidate (kind of work, place, level)?",
                  "options": {"0": "no", "1": "partly", "2": "yes"}},
    "extraction": {"question": "What does the posting itself state? Leave a field empty if it "
                   "isn't stated.",
                   "fields": ["seniority", "remote_type", "employment_type", "salary_min",
                              "salary_max", "currency"]},
    "skills": {"question": "Does the posting ask for this skill?",
               "options": {"required": "required", "preferred": "a plus",
                           "none": "not asked for"}},
    "agent": {"question": "Is the answer correct, supported by the tool results shown, and "
              "what the user asked for?",
              "options": {"0": "wrong or unsupported", "1": "partly", "2": "correct"}},
}  # fmt: skip


def opaque(*parts: str) -> str:
    """An item id that reveals neither the system nor the rank."""
    return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()[:12]


def _postings(session: Session, keys: list[str]) -> dict[str, dict[str, Any]]:
    pairs = [tuple(key.split(":", 1)) for key in keys]
    rows = session.execute(
        select(Source.name, Job.external_id, Job.id, Job.title, Job.location, Job.description,
               Job.url)
        .join(Source, Source.id == Job.source_id)
        .where(Job.external_id.in_([external for _, external in pairs]))
    )  # fmt: skip
    found = {}
    for source, external, job_id, title, location, description, url in rows:
        key = f"{source}:{external}"
        if key in keys:
            found[key] = {"job_id": job_id, "title": title, "location": location,
                          "text": (description or "")[:EXCERPT], "url": url}  # fmt: skip
    return found


def search_items(
    session: Session, data: Path = Path("evals/data"), focus: str | None = None
) -> list[dict[str, Any]]:
    """Every (query, job) pair in the judged pool, so people can grade the same pairs as the
    AI labels and their agreement can be measured. focus "7b": only the Phase 7B pairs the AI
    graded 1, where a second opinion is most likely to differ."""
    queries_file, labels_file = "search_queries.json", "search_labels.json"
    if focus == "7b":
        queries_file, labels_file = "search_benchmark_queries.json", "search_labels_7b_ai.json"
    queries = {q["id"]: q["text"] for q in json.loads((data / queries_file).read_text())["queries"]}
    pool = json.loads((data / labels_file).read_text())["labels"]
    if focus == "7b":
        pool = {q: {k: g for k, g in judged.items() if g == 1} for q, judged in pool.items()}
    keys = sorted({key for judged in pool.values() for key in judged})
    jobs = _postings(session, keys)
    return [
        {"id": opaque("search", query, key), "ref": {"query": query, "key": key},
         "context": {"Query": queries[query]}, "job": jobs[key]}
        for query, judged in pool.items() for key in judged if key in jobs
    ]  # fmt: skip


def candidate_items(
    session: Session, data: Path = Path("evals/data"), focus: str | None = None
) -> list[dict[str, Any]]:
    """focus "7b": only Phase 7B judgements where the facts pull apart (the right work but a bad
    place, pay, level or skills) or the work is only partly right."""
    profiles_file, labels_file = "recommendation_profiles.json", "recommendation_labels_ai.json"
    if focus == "7b":
        profiles_file = "recommendation_benchmark_profiles.json"
        labels_file = "recommendation_labels_7b_ai.json"
    profiles = json.loads((data / profiles_file).read_text())["profiles"]
    pool = json.loads((data / labels_file).read_text())["labels"]
    if focus == "7b":

        def disputed(label: list[Any]) -> bool:
            role, place, pay, level, skills = label
            return role == 1 or (role == 2 and ("bad" in (place, pay) or level == "off"
                                                or skills == "no"))  # fmt: skip

        pool = {n: {k: v for k, v in judged.items() if disputed(v)} for n, judged in pool.items()}
    jobs = _postings(session, sorted({k for judged in pool.values() for k in judged}))

    def describe(profile: dict[str, Any]) -> dict[str, str]:
        return {
            "Wants": ", ".join(profile.get("target_titles", [])),
            "Level": str(profile.get("seniority") or "not stated"),
            "Skills": ", ".join(s["name"] for s in profile.get("skills", [])),
            "Places": ", ".join(profile.get("locations", [])) or "not stated",
            "Workplace": str(profile.get("remote_preference") or "not stated"),
        }

    return [
        {"id": opaque("candidate", name, key), "ref": {"profile": name, "key": key},
         "context": describe(profiles[name]), "job": jobs[key]}
        for name, judged in pool.items() for key in judged if key in jobs
    ]  # fmt: skip


def extraction_items(session: Session, data: Path = Path("evals/data")) -> list[dict[str, Any]]:
    """The pilot postings only. The reserved test postings are refused here on purpose."""
    sample = json.loads((data / "extraction_pilot_sample.json").read_text())["postings"]
    jobs = _postings(session, [row["key"] for row in sample])
    return [
        {"id": opaque("extraction", key), "ref": {"key": key}, "context": {}, "job": job}
        for key, job in jobs.items()
    ]


def skill_items(session: Session, data: Path = Path("evals/data")) -> list[dict[str, Any]]:
    """Each linked skill of each extracted pilot posting, asked about without saying whether
    the system called it required."""
    items = []
    for item in extraction_items(session, data):
        names = session.scalars(
            select(Skill.name).join(JobSkill).where(JobSkill.job_id == item["job"]["job_id"])
        ).all()
        for name in names:
            ref = {**item["ref"], "skill": name}
            item_id = opaque("skills", item["ref"]["key"], name)
            items.append({**item, "id": item_id, "ref": ref, "context": {"Skill": name}})
    return items


def agent_items(result_file: Path) -> list[dict[str, Any]]:
    report = json.loads(result_file.read_text())
    return [
        {"id": opaque("agent", result_file.name, row["scenario"]),
         "ref": {"result": result_file.name, "scenario": row["scenario"]},
         "context": {"User": row["message"],
                     "Tools": "; ".join(f"{s['tool']} {json.dumps(s['arguments'])} ({s['status']})"
                                        for s in row["trace"]) or "none"},
         "job": {"title": "Assistant answer", "text": row["reply"]}}
        for row in report["scenarios"]
    ]  # fmt: skip


def page(kind: str, items: list[dict[str, Any]], *, limit: int | None, seed: int) -> dict[str, Any]:
    """The task: a shuffled, blind subset. `ref` (what the item points at) stays in the task
    file for the import, but the page never shows it."""
    order = sorted(items, key=lambda item: item["id"])
    random.Random(seed).shuffle(order)
    chosen = order[:limit] if limit else order
    created = datetime.now(UTC).isoformat(timespec="seconds")
    task = {"kind": kind, "tool_version": TOOL_VERSION, "created_at": created, "seed": seed,
            "scale": SCALES[kind], "items": chosen}  # fmt: skip
    task["task_id"] = opaque(json.dumps(task, sort_keys=True, default=str))
    return task


def render(task: dict[str, Any]) -> str:
    shown = {
        **task,
        "items": [{k: v for k, v in item.items() if k != "ref"} for item in task["items"]],
    }
    data = json.dumps(shown, ensure_ascii=False, default=str).replace("<", "\\u003c")
    template = files("jobmatch_ai.evals").joinpath("annotate_template.html").read_text("utf-8")
    return template.replace("__DATA__", data)


def validate(task: dict[str, Any], export: dict[str, Any]) -> list[str]:
    """Problems with an exported file; an empty list means it can be imported."""
    problems = []
    if export.get("task_id") != task["task_id"]:
        problems.append("the export belongs to another task page")
    if not str(export.get("annotator", "")).strip():
        problems.append("no annotator name")
    known = {item["id"] for item in task["items"]}
    scale = task["scale"]
    allowed = set(scale.get("options", {}))
    for label in export.get("labels", []):
        if label.get("id") not in known:
            problems.append(f"unknown item {label.get('id')}")
        elif label.get("unjudged"):
            continue
        elif "options" in scale and str(label.get("value")) not in allowed:
            problems.append(f"{label['id']}: {label.get('value')!r} isn't on the scale")
        elif "fields" in scale and not isinstance(label.get("value"), dict):
            problems.append(f"{label['id']}: fields must be an object")
    return problems


def import_labels(task_path: Path, export_path: Path, out_dir: Path = HUMAN_DIR) -> Path:
    task = json.loads(task_path.read_text())
    export = json.loads(export_path.read_text())
    if problems := validate(task, export):
        raise SystemExit("not imported: " + "; ".join(problems))
    refs = {item["id"]: item["ref"] for item in task["items"]}
    labels = [{**label, "ref": refs[label["id"]]} for label in export["labels"]]
    annotator = "".join(c for c in export["annotator"] if c.isalnum() or c in "-_")[:40]
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{task['kind']}_{annotator}_{datetime.now(UTC):%Y%m%d_%H%M%S}.json"
    path.write_text(json.dumps({
        "labels_by": "human",
        "human_reviewed": True,
        "annotator": export["annotator"],
        "kind": task["kind"],
        "task_id": task["task_id"],
        "tool_version": task["tool_version"],
        "blind": True,
        "started_at": export.get("started_at"),
        "exported_at": export.get("exported_at"),
        "judged": sum(not label.get("unjudged") for label in labels),
        "uncertain": sum(bool(label.get("uncertain")) for label in labels),
        "labels": labels,
    }, indent=1, ensure_ascii=False) + "\n")  # fmt: skip
    return path


def main() -> None:
    from jobmatch_ai.db.session import get_engine

    parser = argparse.ArgumentParser(prog="python -m jobmatch_ai.evals.annotate")
    commands = parser.add_subparsers(dest="command", required=True)
    maker = commands.add_parser("page", help="write a blind task page")
    maker.add_argument("kind", choices=sorted(SCALES))
    maker.add_argument("--limit", type=int, default=40)
    maker.add_argument("--seed", type=int, default=0)
    maker.add_argument("--result", type=Path, help="agent: a saved agent_live_*.json")
    maker.add_argument("--focus", choices=["7b"], help="search, candidate: Phase 7B audit sample")
    importer = commands.add_parser("import", help="check and save an exported file")
    importer.add_argument("task", type=Path)
    importer.add_argument("export", type=Path)
    args = parser.parse_args()
    if args.command == "import":
        print("wrote", import_labels(args.task, args.export))
        return
    if args.kind == "agent":
        if not args.result:
            parser.error("agent needs --result evals/results/agent_live_....json")
        items = agent_items(args.result)
    else:
        makers = {"search": search_items, "candidate": candidate_items,
                  "extraction": extraction_items, "skills": skill_items}  # fmt: skip
        if args.focus and args.kind not in ("search", "candidate"):
            parser.error("--focus is for search and candidate")
        with Session(get_engine()) as session:
            if args.kind == "search":
                items = search_items(session, focus=args.focus)
            elif args.kind == "candidate":
                items = candidate_items(session, focus=args.focus)
            else:
                items = makers[args.kind](session)
    task = page(args.kind, items, limit=args.limit, seed=args.seed)
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    stem = REVIEW_DIR / f"annotate_{args.kind}_{task['task_id']}"
    stem.with_suffix(".json").write_text(json.dumps(task, ensure_ascii=False, default=str))
    stem.with_suffix(".html").write_text(render(task))
    print(f"open {stem}.html; keep {stem}.json for the import")


if __name__ == "__main__":
    main()
