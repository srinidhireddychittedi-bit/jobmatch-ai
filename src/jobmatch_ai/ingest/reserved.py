"""Postings reserved for evaluation, which extraction must never send to an LLM.

The list ships inside the package (reserved_postings.json) and is read by package path, so it
is found from any working directory and in the production image. It fails closed: if the list
can't be read, `reserved_keys` raises and extraction doesn't start. (Before, the list was read
from evals/data relative to the working directory and a missing file meant "nothing reserved".)
"""

import json
from functools import cache
from importlib.resources import files
from importlib.resources.abc import Traversable
from pathlib import Path

RESERVED: Traversable = files("jobmatch_ai.ingest") / "reserved_postings.json"


class ReservedListError(RuntimeError):
    """The reserved-posting list is missing or unreadable: extraction must not run."""


def load(path: Traversable | Path = RESERVED) -> frozenset[str]:
    try:
        sets = json.loads(path.read_text())["sets"]
        keys = frozenset(key for item in sets for key in item["keys"])
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ReservedListError(f"can't read the reserved postings ({path}): {exc}") from None
    if not keys:
        raise ReservedListError(f"the reserved-posting list {path} is empty")
    return keys


@cache
def reserved_keys() -> frozenset[str]:
    """Every reserved "source:external_id". Raises ReservedListError rather than returning an
    empty set."""
    return load()
