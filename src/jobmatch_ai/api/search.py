"""POST /search: hybrid job search. The logic lives in jobmatch_ai/search/service.py.

POST with a JSON body rather than GET with query parameters, because the
request has nested filters and lists. (Elasticsearch and OpenSearch make
the same choice for their search APIs.)
"""

from fastapi import APIRouter, Request

from jobmatch_ai import ratelimit
from jobmatch_ai.api.deps import DbSession, OptionalUserId, SearchServicesDep, client_ip
from jobmatch_ai.config import get_settings
from jobmatch_ai.profile.store import load_profile
from jobmatch_ai.search.service import SearchRequest, SearchResponse, search

router = APIRouter(tags=["search"])


@router.post("/search", response_model=SearchResponse)
def search_jobs(
    request: SearchRequest,
    http: Request,
    db: DbSession,
    services: SearchServicesDep,
    user_id: OptionalUserId,
) -> SearchResponse:
    """Search active jobs by text and filters.

    - `query`: free text, e.g. "remote python backend jobs in Europe paying over 60k".
      With `understand` on (default), filters are read out of it.
    - `filters`: explicit filters; each one set here overrides the parsed one.
    - `mode`: `hybrid` (default), `fulltext` or `vector`.
    - `rerank`: rescore the top 50 with a cross-encoder (slower, first call loads the model).

    Each result says how it was found (`scores`) and credits its source (`attribution`).
    Works without an account. When signed in, the words you excluded in your preferences
    apply too, as they do in recommendations and in the assistant.

    Limited per user when signed in, else per address (docs/security.md).
    """
    if user_id:
        ratelimit.hit(db, "search_user", f"user:{user_id}")
    else:
        ratelimit.hit(db, "search_ip", f"ip:{client_ip(http)}")
    db.commit()
    stored = load_profile(db, user_id, services.embedder.model_name) if user_id else None
    if stored and stored.profile.excluded_keywords:
        words = list(dict.fromkeys([*request.filters.exclude_keywords,
                                    *stored.profile.excluded_keywords]))  # fmt: skip
        filters = request.filters.model_copy(update={"exclude_keywords": words})
        request = request.model_copy(update={"filters": filters})
    response = search(db, request, services)
    if get_settings().demo_mode:
        db.rollback()  # the demonstration keeps nothing a visitor typed
    else:
        db.commit()  # keep the query_log row
    return response
