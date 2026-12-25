"""Request-ID, access-log, error, security-header and same-origin middleware.

For every HTTP request this:
  - reuses the caller's X-Request-ID header if it looks safe, otherwise makes a new one,
  - puts it in a ContextVar so every log line during the request carries it,
  - returns it in the X-Request-ID response header (so a user can quote it in a bug report),
  - logs one "request finished" line with method, path, status and latency,
  - counts it for the metrics (metrics.py) under its route template, never its real path,
  - turns an unexpected exception into a safe 500 answer that quotes the request id, and
  - adds the standard security headers to every answer.
"""

import logging
import re
import time
import uuid
from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from fastapi.responses import JSONResponse

from jobmatch_ai.api import errors
from jobmatch_ai.config import get_settings
from jobmatch_ai.logging_config import request_id_var
from jobmatch_ai.metrics import RECORDER

logger = logging.getLogger("jobmatch.access")

REQUEST_ID_HEADER = "X-Request-ID"

# Only accept short, plain IDs from clients, so nobody can inject
# newlines or huge strings into our logs through this header.
_SAFE_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")

# The API only returns JSON and event streams, so it can forbid everything a page could do.
# The web app's pages get their own policy (web/proxy.ts).
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Cross-Origin-Resource-Policy": "same-origin",
}


async def request_id_middleware(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    incoming = request.headers.get(REQUEST_ID_HEADER, "")
    request_id = incoming if _SAFE_ID.match(incoming) else uuid.uuid4().hex

    # set() returns a token; reset(token) restores the previous value afterwards.
    token = request_id_var.set(request_id)
    start = time.perf_counter()
    status_code = 500  # assume failure until we get a response
    try:
        try:
            response = await call_next(request)
        except Exception:
            # The full error goes to the log; the client gets an id to quote, no internals.
            logger.exception("unhandled error", extra={"path": request.url.path})
            response = JSONResponse(
                errors.body(500, errors.INTERNAL, request_id=request_id), status_code=500
            )
        status_code = response.status_code
        if status_code == 413 and response.media_type != "application/json":
            # The body-size limit answers in plain text, before any handler; same shape here.
            response = JSONResponse(errors.body(413, errors.FRIENDLY[413]), status_code=413)
        response.headers.update(SECURITY_HEADERS)
        response.headers[REQUEST_ID_HEADER] = request_id
        return response
    finally:
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        route = request.scope.get("route")
        RECORDER.request(getattr(route, "path", "unmatched"), request.method, status_code,
                         latency_ms)  # fmt: skip
        logger.info(
            "request finished",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status": status_code,
                "latency_ms": latency_ms,
            },
        )
        request_id_var.reset(token)


SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


async def same_origin_middleware(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Refuse changes sent by a page of another site (cross-site request forgery).

    Browsers always send `Origin` with a POST, PUT or DELETE from a script or form, and a page
    can't fake it. Requests without it come from tools such as curl, which can't use a
    visitor's cookie anyway. The session cookie is also SameSite=Strict; this is the second lock.
    """
    if request.method in SAFE_METHODS:
        return await call_next(request)
    origin = request.headers.get("origin")
    own = f"{request.url.scheme}://{request.url.netloc}"
    foreign = origin is not None and origin != own and origin not in get_settings().web_origins
    # Browsers also say where a request comes from in Sec-Fetch-Site, which pages can't set.
    if foreign or request.headers.get("sec-fetch-site") == "cross-site":
        # The origin helps find a misconfiguration: a web app on a port or host name that
        # JOBMATCH_WEB_ORIGINS doesn't list (it is a site address, not personal data).
        logger.warning(
            "cross-site request refused",
            extra={"path": request.url.path, "origin": (origin or "")[:100]},
        )
        return JSONResponse(
            errors.body(403, "Cross-site request refused.", "cross_site"), status_code=403
        )
    return await call_next(request)


# The public demonstration answers only these; everything else is refused before any handler
# runs. A list of what is allowed, not of what is forbidden: an endpoint added later stays
# closed in the demonstration until it is added here on purpose (docs/demo-mode.md).
DEMO_ROUTES = [
    ({"GET", "HEAD"}, re.compile(r"/(health|ready|config)")),
    ({"GET", "HEAD"}, re.compile(r"/jobs/\d{1,19}")),
    ({"GET", "HEAD"}, re.compile(r"/demo/walkthrough")),
    ({"POST"}, re.compile(r"/search")),
    # Always "not signed in" here (nothing can sign in), which the web app expects to hear.
    ({"GET"}, re.compile(r"/auth/me")),
]
DEMO_REFUSAL = (
    "This is a portfolio demonstration with made-up jobs: accounts, résumé upload and the "
    "assistant are switched off."
)


async def demo_mode_middleware(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Installed only with JOBMATCH_DEMO_MODE (api/app.py)."""
    path, method = request.url.path, request.method
    if any(method in methods and pattern.fullmatch(path) for methods, pattern in DEMO_ROUTES):
        response = await call_next(request)
    else:
        response = JSONResponse(errors.body(403, DEMO_REFUSAL, "demo_mode"), status_code=403)
    # Search engines: don't list the demonstration's pages or its made-up jobs.
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    return response
