"""Grow the skill vocabulary from names that didn't match, with a person deciding.

  uv run python -m jobmatch_ai.evals.vocabulary coverage   # share of names that match
  uv run python -m jobmatch_ai.evals.vocabulary new        # names nobody has classified yet
  uv run python -m jobmatch_ai.evals.vocabulary apply      # add the rows marked "accept"

Nothing is added on its own. skill_candidates.csv holds the proposals; write "accept" or "reject"
in its first column. skill_mentions_classified.csv says what every unmatched name is.
The postings reserved for the final test are never read.
"""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from sqlalchemy.orm import Session

from jobmatch_ai.db.session import get_engine
from jobmatch_ai.evals.backfill import active_jobs, held_out, pilot_keys
from jobmatch_ai.ingest.enrich import payload_to_raw
from jobmatch_ai.ingest.extraction import cached_extraction
from jobmatch_ai.ingest.skills import SkillMatcher, load_vocabulary, skill_key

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


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m jobmatch_ai.evals.vocabulary")
    parser.add_argument("command", choices=["coverage", "new", "apply"])
    command = parser.parse_args().command

    if command == "apply":
        before = load_vocabulary()
        after = merge(before, read_csv(CANDIDATES))
        VOCABULARY.write_text(json.dumps(after, indent=1, ensure_ascii=False) + "\n")
        print(f"{len(before)} skills before, {len(after)} now. Next, run:")
        print("  uv run python -m jobmatch_ai.ingest seed-skills")
        print("  uv run python -m jobmatch_ai.ingest rebuild")
        return

    with Session(get_engine()) as session:
        matcher = SkillMatcher(session)
        names = extracted_names(session)
    if command == "coverage":
        for group, postings in names.items():
            mentions = [name for posting in postings for name in posting]
            matched = sum(bool(matcher.match(name)) for name in mentions)
            empty = sum(not any(matcher.match(name) for name in posting) for posting in postings)
            print(
                f"{group}: {matched} of {len(mentions)} names match; "
                f"{empty} of {len(postings)} postings have no known skill"
            )
        return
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
