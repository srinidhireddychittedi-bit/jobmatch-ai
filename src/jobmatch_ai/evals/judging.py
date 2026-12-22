"""Blind automated judging of a pool: a reading sheet, then a strict merge of the answers.

  uv run python -m jobmatch_ai.evals.judging sheet search POOL.json SHEET_NAME
  uv run python -m jobmatch_ai.evals.judging merge search SHEET_NAME ANSWERS.txt

The sheet lists each pooled job once, with every query or candidate that needs a judgement
for it. It shows no method, rank or earlier label; jobs are shuffled and pairs have opaque ids
(annotate.opaque). Sheets contain posting text, so they go to evals/review/, which Git ignores.

Answers are one line per pair: `<id> <grade>` for search, `<id> <role> <place> <pay> <level>
<skills>` for candidates. `merge` refuses unknown ids, invalid values and pairs that already
have a grade, and writes into an AI label file, never into a human one.
"""

import argparse
import html
import json
import random
import re
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from jobmatch_ai.db.models import Company, Job, Source
from jobmatch_ai.evals.annotate import REVIEW_DIR, opaque

DATA = Path("evals/data")
TARGETS = {
    "search": DATA / "search_labels_7b_ai.json",
    "candidate": DATA / "recommendation_labels_7b_ai.json",
}
CUES = re.compile(
    r"(require|must|experience|you have|you bring|skills|qualif|profil|anforderung|erfahrung|"
    r"kenntnisse|remote|hybrid|office|salary|gehalt|€|\$|£|chf)",
    re.I,
)
VALUES = {
    "place": {"ok", "bad", "unknown"},
    "pay": {"ok", "bad", "unknown"},
    "level": {"ok", "off", "unknown"},
    "skills": {"ok", "partial", "no", "unknown"},
}


def excerpt(text: str, head: int, extra: int) -> str:
    """The opening of a posting and its sentences about requirements, place and pay."""
    clean = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", text or "")).split())
    sentences = re.split(r"(?<=[.!?•])\s+", clean[head:])
    picked, size = [], 0
    for sentence in sentences:
        if CUES.search(sentence) and size < extra:
            picked.append(sentence[:220])
            size += len(picked[-1])
    return clean[:head] + (" … " + " … ".join(picked) if picked else "")


def _jobs(session: Session, keys: set[str]) -> dict[str, dict[str, Any]]:
    externals = [key.split(":", 1)[1] for key in keys]
    rows = session.execute(
        select(Source.name, Job.external_id, Job.title, Company.name, Job.location,
               Job.remote_type, Job.seniority, Job.salary_min, Job.salary_max, Job.currency,
               Job.description)
        .join(Source, Source.id == Job.source_id)
        .outerjoin(Company, Company.id == Job.company_id)
        .where(Job.external_id.in_(externals))
    )  # fmt: skip
    out = {}
    for source, external, title, company, place, remote, level, low, high, currency, text in rows:
        key = f"{source}:{external}"
        if key in keys:
            pay = f"{low or ''}-{high or ''} {currency or ''}".strip(" -") if low or high else "?"
            out[key] = {"title": title, "company": company, "place": place, "remote": remote,
                        "level": level, "pay": pay, "text": text}  # fmt: skip
    return out


def sheet(
    session: Session, kind: str, pool: dict[str, list[str]], contexts: dict[str, str], seed: int = 0
) -> tuple[str, dict[str, dict[str, str]]]:
    """The reading sheet and the id -> (unit, key) map that `merge` needs."""
    by_job: dict[str, list[str]] = {}
    for unit, keys in pool.items():
        for key in keys:
            by_job.setdefault(key, []).append(unit)
    jobs = _jobs(session, set(by_job))
    order = sorted(by_job)
    random.Random(seed).shuffle(order)
    head, extra = (250, 200) if kind == "search" else (300, 350)
    lines = ["# Legend", *(f"{unit}: {text}" for unit, text in sorted(contexts.items())), ""]
    refs = {}
    for number, key in enumerate(order, start=1):
        job = jobs.get(key)
        if job is None:
            continue
        lines.append(
            f"J{number} {job['title']} | {job['company'] or '?'} | {job['place'] or '?'} | "
            f"remote:{job['remote'] or '?'} | level:{job['level'] or '?'} | pay:{job['pay']}"
        )
        lines.append("  " + excerpt(job["text"], head, extra))
        asks = []
        for unit in sorted(by_job[key]):
            item = opaque(kind, unit, key)
            refs[item] = {"unit": unit, "key": key}
            asks.append(f"[{item}] {unit}")
        lines.append("  judge: " + ", ".join(asks))
        lines.append("")
    return "\n".join(lines), refs


def parse_answer(kind: str, parts: list[str]) -> Any:
    if kind == "search":
        if len(parts) != 1 or parts[0] not in ("0", "1", "2"):
            raise ValueError(f"a search grade is 0, 1 or 2, not {parts}")
        return int(parts[0])
    if len(parts) != 5 or parts[0] not in ("0", "1", "2"):
        raise ValueError(f"a candidate judgement is role place pay level skills, not {parts}")
    role, *rest = parts
    for field, value in zip(("place", "pay", "level", "skills"), rest, strict=True):
        if value not in VALUES[field]:
            raise ValueError(f"{field} must be one of {sorted(VALUES[field])}, not {value!r}")
    return [int(role), *rest]


def merge(kind: str, refs: dict[str, dict[str, str]], answers: str, target: Path) -> int:
    document: dict[str, Any] = (
        json.loads(target.read_text()) if target.exists() else {"labels_by": "ai", "labels": {}}
    )
    if document.get("labels_by") != "ai":
        raise SystemExit(f"{target} is not an AI label file; refusing to write into it")
    labels: dict[str, dict[str, Any]] = document["labels"]
    added = 0
    for line in answers.splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        item, *parts = line.split()
        if item not in refs:
            raise SystemExit(f"unknown id {item}")
        unit, key = refs[item]["unit"], refs[item]["key"]
        if key in labels.get(unit, {}):
            raise SystemExit(f"{unit} / {key} already has a judgement")
        labels.setdefault(unit, {})[key] = parse_answer(kind, parts)
        added += 1
    document["labels"] = {u: dict(sorted(v.items())) for u, v in sorted(labels.items())}
    target.write_text(json.dumps(document, indent=1, ensure_ascii=False) + "\n")
    return added


def contexts_for(kind: str) -> dict[str, str]:
    if kind == "search":
        queries = json.loads((DATA / "search_benchmark_queries.json").read_text())["queries"]
        return {q["id"]: q["text"] for q in queries}
    profiles = json.loads((DATA / "recommendation_benchmark_profiles.json").read_text())["profiles"]

    def show(value: Any) -> str:
        if not isinstance(value, list):
            return str(value)
        return ", ".join(str(v["name"]) if isinstance(v, dict) else str(v) for v in value)

    return {
        name: "; ".join(f"{field}={show(value)}" for field, value in data.items())
        for name, data in profiles.items()
    }


def main() -> None:
    from jobmatch_ai.db.session import get_engine

    parser = argparse.ArgumentParser(prog="python -m jobmatch_ai.evals.judging")
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("sheet")
    make.add_argument("kind", choices=sorted(TARGETS))
    make.add_argument("pool", type=Path)
    make.add_argument("name")
    take = commands.add_parser("merge")
    take.add_argument("kind", choices=sorted(TARGETS))
    take.add_argument("name")
    take.add_argument("answers", type=Path)
    args = parser.parse_args()
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    if args.command == "sheet":
        with Session(get_engine()) as session:
            text, refs = sheet(session, args.kind, json.loads(args.pool.read_text()),
                               contexts_for(args.kind))  # fmt: skip
        (REVIEW_DIR / f"{args.name}.txt").write_text(text)
        (REVIEW_DIR / f"{args.name}_refs.json").write_text(json.dumps(refs))
        print(
            f"{len(refs)} pairs on {text.count(chr(10) + 'J')} jobs -> {REVIEW_DIR}/{args.name}.txt"
        )
        return
    refs = json.loads((REVIEW_DIR / f"{args.name}_refs.json").read_text())
    added = merge(args.kind, refs, args.answers.read_text(), TARGETS[args.kind])
    print(f"added {added} judgements to {TARGETS[args.kind]}")


if __name__ == "__main__":
    main()
