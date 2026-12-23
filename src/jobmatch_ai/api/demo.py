"""GET /demo/walkthrough: the recorded demonstration of the features a visitor of the public
demonstration can't try (résumé, recommendations, assistant). Recorded once with made-up people
and jobs and a scripted model (python -m jobmatch_ai.demo record); served as stored."""

import json
from functools import lru_cache
from typing import Any

from fastapi import APIRouter

from jobmatch_ai.api.errors import ApiError
from jobmatch_ai.demo import WALKTHROUGH

router = APIRouter(tags=["demo"])


@lru_cache
def _recorded() -> dict[str, Any] | None:
    if not WALKTHROUGH.exists():
        return None
    data: dict[str, Any] = json.loads(WALKTHROUGH.read_text())
    return data


@router.get("/demo/walkthrough")
def walkthrough() -> dict[str, Any]:
    recorded = _recorded()
    if recorded is None:
        raise ApiError(404, "No walkthrough has been recorded yet.", "not_recorded")
    return recorded
