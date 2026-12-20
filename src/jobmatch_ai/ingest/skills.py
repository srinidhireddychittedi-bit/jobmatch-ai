"""Skill vocabulary: map raw skill mentions to canonical skills.

"Postgres", "PostgreSQL" and "psql" must count as ONE skill, or skill
reports, skill-gap analysis and matching all go wrong. So:
  - skills_vocabulary.json lists canonical names with their aliases,
  - `sync_vocabulary` loads it into the `skills` table (safe to re-run),
  - `SkillMatcher` maps any raw mention to a skill id via name or alias.

Unknown mentions are dropped, not added as new skills. The LLM and source
tags produce lots of noise ("team player", "Remote", "fast-paced"), and
letting it into the vocabulary would ruin the reports. Unknown mentions
are counted, so the vocabulary can be grown deliberately.

Matching is exact after a few fixed rewrites ("HashiCorp Terraform" -> "terraform",
"python programming" -> "python"). There is no fuzzy matching on purpose: "java" is
one edit away from "lava" and a prefix of "javascript", and a false skill is worse than a
missing one.
"""

import hashlib
import json
import re
from collections.abc import Iterator
from functools import lru_cache
from importlib.resources import files

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from jobmatch_ai.db.models import Skill


def skill_key(raw: str) -> str:
    """Lookup key: lower-case, single spaces, no surrounding punctuation.
    Inner punctuation is kept because it matters: c++, c#, node.js, ci/cd."""
    return " ".join(raw.lower().split()).strip(" .,;:!?()[]'\"")


# Words that don't change which skill is meant, only before or after a known name.
_VENDORS = {"hashicorp", "apache", "microsoft", "google", "amazon"}
_GENERIC_ENDINGS = {
    "programming", "development", "scripting", "framework", "language", "administration",
    "queries", "architecture", "pipelines", "experience", "skills", "knowledge", "kenntnisse",
    "tools", "tooling", "stack", "stacks",
}  # fmt: skip
# "AWS Lambda" is evidence of AWS. "Azure DevOps" is a separate product, not the cloud.
_PLATFORMS = {"aws ": "aws", "azure ": "azure", "gcp ": "gcp", "google cloud ": "gcp"}
_NOT_THE_PLATFORM = {"azure devops"}


def _rewrites(raw: str) -> Iterator[str]:
    """Spellings to look up, most exact first."""
    key = skill_key(raw)
    yield key
    yield key.replace("-", " ")
    # "Python 3.12" -> "python"; "AWS (EC2, S3)" -> "aws". A digit inside a short word is
    # part of its name: "c4" is not "c" and "r2" is not "r".
    head = skill_key(re.split(r"\(|(?<=\s)\d|(?<=\w{3})\d", key, maxsplit=1)[0])
    yield head
    words = head.split()
    if len(words) > 1 and words[0] in _VENDORS:
        yield " ".join(words[1:])
    if len(words) > 1 and words[-1] in _GENERIC_ENDINGS:
        yield " ".join(words[:-1])
    if len(head) > 3:
        yield head.removesuffix("s") if head.endswith("s") else head + "s"
    for prefix, platform in _PLATFORMS.items():
        if head.startswith(prefix) and head not in _NOT_THE_PLATFORM:
            yield platform


def load_vocabulary() -> list[dict[str, list[str] | str]]:
    text = files("jobmatch_ai.ingest").joinpath("skills_vocabulary.json").read_text("utf-8")
    vocabulary: list[dict[str, list[str] | str]] = json.loads(text)
    return vocabulary


@lru_cache
def _names_by_key() -> dict[str, list[str]]:
    """Every name and alias -> all names of that skill."""
    table: dict[str, list[str]] = {}
    for entry in load_vocabulary():
        names = [str(entry["name"]), *entry["aliases"]]
        table.update({skill_key(name): names for name in names})
    return table


def vocabulary_version() -> str:
    """Short hash of the vocabulary file. Skill scores are only comparable with the same value."""
    data = files("jobmatch_ai.ingest").joinpath("skills_vocabulary.json").read_bytes()
    return hashlib.sha256(data).hexdigest()[:12]


def skill_aliases(raw: str) -> list[str]:
    """`raw` and, if it is exactly a known skill, its other names (k8s -> kubernetes)."""
    return [raw, *_names_by_key().get(skill_key(raw), [])]


def sync_vocabulary(
    session: Session, vocabulary: list[dict[str, list[str] | str]] | None = None
) -> int:
    """Insert new skills and update aliases of existing ones. Returns the row count."""
    vocabulary = load_vocabulary() if vocabulary is None else vocabulary
    for entry in vocabulary:
        statement = insert(Skill).values(name=entry["name"], aliases=entry["aliases"])
        session.execute(
            statement.on_conflict_do_update(
                index_elements=[Skill.name], set_={"aliases": statement.excluded.aliases}
            )
        )
    return len(vocabulary)


class SkillMatcher:
    """In-memory lookup from skill_key -> skill id, loaded once per sync."""

    def __init__(self, session: Session) -> None:
        self._ids: dict[str, int] = {}
        self.names: dict[int, str] = {}
        for skill in session.scalars(select(Skill)):
            self._ids[skill_key(skill.name)] = skill.id
            self.names[skill.id] = skill.name
            for alias in skill.aliases:
                self._ids[skill_key(alias)] = skill.id
        self.unknown: dict[str, int] = {}  # mention -> times seen (for growing the vocabulary)

    def _lookup(self, raw: str) -> int | None:
        return next((self._ids[k] for k in _rewrites(raw) if k in self._ids), None)

    def match(self, raw: str) -> set[int]:
        """Skill ids for one mention. Usually one, but "AWS/GCP" and "JavaScript (Node.js)"
        name two."""
        skill_id = self._lookup(raw)
        if skill_id is not None and "(" not in raw:
            return {skill_id}
        parts = [p for p in re.split(r"\s*[/,()]\s*", raw.lower()) if p]
        found = {part: self._lookup(part) for part in parts} if len(parts) > 1 else {}
        ids = {
            skill_id
            for part, skill_id in found.items()
            # "Go" and "R" are also ordinary words: only trust them if every part is a skill.
            if skill_id is not None and (len(part) > 2 or None not in found.values())
        }
        if skill_id is not None:
            ids.add(skill_id)
        if not ids and (key := skill_key(raw)):
            self.unknown[key] = self.unknown.get(key, 0) + 1
        return ids
