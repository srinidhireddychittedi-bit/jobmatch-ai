"""Grow the skill vocabulary from names that didn't match, with a person deciding.

  uv run python -m jobmatch_ai.evals.vocabulary coverage   # measure and save a report
  uv run python -m jobmatch_ai.evals.vocabulary new        # names nobody has classified yet
  uv run python -m jobmatch_ai.evals.vocabulary apply      # add the rows marked "accept"
  uv run python -m jobmatch_ai.evals.vocabulary apply --automated   # and the automated ones

Nothing is added on its own. skill_candidates.csv holds the proposals. The first column,
"decision", belongs to a person: "accept" or "reject". The automated_* columns hold an AI
assistant's decisions (accept, reject or defer) and only count with --automated; a person's
decision on the same row always wins.
skill_mentions_classified.csv says what every unmatched name is.
The postings reserved for the final test are never read.
"""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from jobmatch_ai.db.models import JobSkill
from jobmatch_ai.db.session import get_engine
from jobmatch_ai.evals import results
from jobmatch_ai.evals.backfill import active_jobs, held_out, pilot_keys
from jobmatch_ai.evals.extraction_eval import AI_LABELS, AUTOMATED_LABELS, load_labels, score
from jobmatch_ai.ingest.enrich import payload_to_raw, tag_skills
from jobmatch_ai.ingest.extraction import cached_extraction
from jobmatch_ai.ingest.skills import SkillMatcher, load_vocabulary, skill_key, vocabulary_version

CANDIDATES = Path("evals/data/skill_candidates.csv")
CLASSIFIED = Path("evals/data/skill_mentions_classified.csv")
VOCABULARY = Path("src/jobmatch_ai/ingest/skills_vocabulary.json")

Entry = dict[str, list[str] | str]


def merge(vocabulary: list[Entry], rows: list[dict[str, str]]) -> list[Entry]:
    """Add the accepted rows. A name that already means another skill is an error."""
    merged = [{"name": e["name"], "aliases": list(e["aliases"])} for e in vocabulary]
    owner = {
        skill_key(name): str(entry["name"])
        for entry in merged
        for name in [str(entry["name"]), *entry["aliases"]]
    }
    by_name = {str(entry["name"]): entry for entry in merged}
    for row in rows:
        decision = row["decision"].strip().lower()
        if decision not in ("", "accept", "reject"):
            raise ValueError(f"{row['skill']}: write accept, reject or nothing, not {decision!r}")
        if decision != "accept":
            continue
        skill = row["skill"].strip()
        if skill not in by_name:
            if skill_key(skill) in owner:
                raise ValueError(f"{skill!r} is already a name for {owner[skill_key(skill)]!r}")
            by_name[skill] = {"name": skill, "aliases": []}
            merged.append(by_name[skill])
            owner[skill_key(skill)] = skill
        for alias in filter(None, (part.strip() for part in row["aliases"].split(";"))):
            current = owner.setdefault(skill_key(alias), skill)
            if current != skill:
                raise ValueError(f"{alias!r} can't mean {skill!r}: it already means {current!r}")
            aliases = by_name[skill]["aliases"]
            assert isinstance(aliases, list)
            if alias != skill and alias not in aliases:
                aliases.append(alias)
    return merged


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as file:  # Excel adds a byte-order mark
        return list(csv.DictReader(file))


def with_automated_decisions(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    """The rows as `merge` expects them. Deferred rows stay undecided."""
    decided = []
    for row in rows:
        if not row["decision"].strip() and row["automated_decision"] in ("accept", "reject"):
            row = {
                **row,
                "decision": row["automated_decision"],
                "aliases": row["automated_aliases"],
            }
        decided.append(row)
    return decided


def extracted_names(session: Session) -> dict[str, list[list[str]]]:
    """The skill names of every extracted posting, for the pilot and for the backfill."""
    reserved, pilot = held_out(), pilot_keys()
    found: dict[str, list[list[str]]] = {"pilot": [], "backfill": []}
    for key, (_, job) in active_jobs(session).items():
        if key in reserved or job.extraction_hash is None:
            continue
        extraction = cached_extraction(session, payload_to_raw(job.source_payload))
        if extraction:
            found["pilot" if key in pilot else "backfill"].append(
                [*extraction.required_skills, *extraction.nice_to_have_skills]
            )
    return found


def measure(session: Session) -> dict[str, Any]:
    """What the vocabulary now in the database recognises. Uses stored answers, no LLM."""
    matcher = SkillMatcher(session)
    report: dict[str, Any] = {"skills": len(matcher.names)}
    translations = {row["name"] for row in read_csv(CLASSIFIED) if row["class"] == "translation"}
    for group, postings in extracted_names(session).items():
        mentions = [name for posting in postings for name in posting]
        foreign = [name for name in mentions if " ".join(name.lower().split()) in translations]
        report[group] = {
            "postings": len(postings),
            "names": len(mentions),
            "matched": sum(bool(matcher.match(name)) for name in mentions),
            "translated names": len(foreign),
            "translated matched": sum(bool(matcher.match(name)) for name in foreign),
            "postings without a known skill": sum(
                not any(matcher.match(name) for name in posting) for posting in postings
            ),
        }
    stored = session.execute(
        select(
            func.count(),
            func.count(JobSkill.job_id.distinct()),
            func.count().filter(JobSkill.required),
        ).select_from(JobSkill)
    ).one()
    report["stored jobs"] = {
        "skill links": stored[0],
        "jobs with a skill": stored[1],
        "required links": stored[2],
    }
    reserved = held_out()
    jobs = [row for key, row in active_jobs(session).items() if key not in reserved]
    tagged = Counter(
        matcher.names[skill_id]
        for source, job in jobs
        for skill_id in {
            skill_id
            for tag in tag_skills(payload_to_raw(job.source_payload), source)
            for skill_id in matcher.match(tag)
        }
    )
    report["source tags"] = {
        "skill links from tags": tagged.total(),
        "postings with the skill sales from a tag": tagged["sales"],
    }
    report["scores"] = {
        path.stem.removeprefix("extraction_pilot_labels_"): {
            key: value
            for key, value in score(session, load_labels(path))["stages"]["after grounding"].items()
            if key != "fields"
        }
        for path in (AI_LABELS, AUTOMATED_LABELS)
    }
    return report


def to_markdown(report: dict[str, Any]) -> str:
    rows = [["skills in the vocabulary", report["skills"]]]
    for group in ("pilot", "backfill", "stored jobs", "source tags"):
        rows += [[f"{group}: {k}", v] for k, v in report[group].items()]
    for labels, scores in report["scores"].items():
        for name, value in scores.items():
            if name == "skills":
                rows.append(
                    [
                        f"{labels} labels: right / extra / missed",
                        f"{value['right']} / {value['extra']} / {value['missed']}",
                    ]
                )
            else:
                rows.append([f"{labels} labels: {name}", results.fmt(value)])
    lines = [
        f"# Vocabulary coverage: {report['generated_at']}",
        "",
        f"Commit `{report['commit']}`, dataset `{report['dataset_version']}`, vocabulary "
        f"`{report['vocabulary_version']}`. Measured on the database as it is. Both label sets "
        "were made by an AI assistant; no human has reviewed them.",
        "",
        *results.table(["Measure", "Value"], rows),
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m jobmatch_ai.evals.vocabulary")
    parser.add_argument("command", choices=["coverage", "new", "apply"])
    parser.add_argument("--automated", action="store_true", help="apply: use both decisions")
    args = parser.parse_args()
    command = args.command

    if command == "apply":
        before = load_vocabulary()
        rows = read_csv(CANDIDATES)
        after = merge(before, with_automated_decisions(rows) if args.automated else rows)
        VOCABULARY.write_text(json.dumps(after, indent=1, ensure_ascii=False) + "\n")
        print(f"{len(before)} skills before, {len(after)} now. Next, run:")
        print("  uv run python -m jobmatch_ai.ingest rebuild")
        return

    with Session(get_engine()) as session:
        if command == "coverage":
            report = results.stamp(
                "vocabulary_coverage",
                dataset_version=results.dataset_version(session),
                vocabulary_version=vocabulary_version(),
                **measure(session),
            )
            print("wrote", results.save(report, to_markdown(report)))
            return
        matcher = SkillMatcher(session)
        names = extracted_names(session)
    known = {row["name"] for row in read_csv(CLASSIFIED)}
    unknown = Counter(
        " ".join(name.lower().split())
        for postings in names.values()
        for posting in postings
        for name in posting
        if not matcher.match(name)
    )
    for name, count in unknown.most_common():
        if name not in known:
            print(f"{count}\t{name}")


if __name__ == "__main__":
    main()
