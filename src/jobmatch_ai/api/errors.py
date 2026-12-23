"""One shape for every error the API returns.

    {"detail": "A sentence a person can read.", "code": "rate_limited"}

`detail` is written for the user and never contains internals: no stack trace, SQL, file
path, token or the input that failed. `code` is stable, for programs (the web app picks its
message by it). Invalid input adds `errors`: [{"field": "email", "message": "..."}]. An
unexpected failure adds `request_id`, which is in the server log with the full error.
"""

import logging
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError
from starlette.exceptions import HTTPException as StarletteHTTPException

from jobmatch_ai.ratelimit import RateLimited

logger = logging.getLogger(__name__)

CODES = {
    400: "bad_request",
    401: "not_signed_in",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    413: "too_large",
    415: "unsupported_type",
    422: "invalid_input",
    429: "rate_limited",
    500: "internal_error",
    502: "unavailable",
    503: "unavailable",
    504: "timeout",
}
# Said instead of a bare status phrase such as "Not Found" (the framework's default).
FRIENDLY = {
    400: "This request couldn't be understood.",
    401: "Please sign in.",
    403: "This isn't allowed.",
    404: "Not found.",
    405: "This action isn't available here.",
    413: "This is too large to send. Please shorten it or choose a smaller file.",
    415: "This type of content isn't accepted.",
    429: "Too many requests. Please wait a little and try again.",
    503: "A service we depend on isn't available right now. Please try again later.",
    504: "This took too long. Please try again.",
}
INTERNAL = "Something went wrong on our side. Please try again in a moment."


class ApiError(HTTPException):
    """An HTTPException with its own code, e.g. ApiError(401, "...", "invalid_credentials")."""

    def __init__(
        self, status: int, detail: str, code: str, headers: dict[str, str] | None = None
    ) -> None:
        super().__init__(status, detail, headers)
        self.code = code


def body(status: int, detail: Any, code: str | None = None, **extra: Any) -> dict[str, Any]:
    if not isinstance(detail, str) or detail == HTTPStatus(status).phrase:
        detail = FRIENDLY.get(status, INTERNAL if status >= 500 else "This request failed.")
    return {"detail": detail, "code": code or CODES.get(status, "error"), **extra}


def wait_text(seconds: int) -> str:
    if seconds < 90:
        return f"{seconds} second{'s' if seconds != 1 else ''}"
    minutes = round(seconds / 60)
    return f"{minutes} minute{'s' if minutes != 1 else ''}"


def _field(loc: tuple[Any, ...]) -> str:
    parts = [str(p) for p in loc if p not in ("body", "query", "path", "form")]
    return ".".join(parts) or "request"


def _message(error: dict[str, Any]) -> str:
    text = str(error.get("msg", "is not valid"))
    return text.removeprefix("Value error, ")


def install(app: FastAPI) -> None:
    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = exc.code if isinstance(exc, ApiError) else None
        return JSONResponse(
            body(exc.status_code, exc.detail, code), exc.status_code, headers=exc.headers
        )

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Only where and why: the rejected value itself ("input") may be a password.
        errors = [{"field": _field(e.get("loc", ())), "message": _message(e)}
                  for e in exc.errors()[:10]]  # fmt: skip
        summary = "; ".join(f"{e['field']}: {e['message']}" for e in errors[:3])
        return JSONResponse(body(422, f"Please check: {summary}.", errors=errors), 422)

    @app.exception_handler(OperationalError)
    async def database_down(request: Request, exc: OperationalError) -> JSONResponse:
        # Most often the database is unreachable or restarting: the request may work again
        # in a moment, so 503 with a short Retry-After, not a 500 that says "bug".
        logger.error("database unavailable", extra={"path": request.url.path})
        return JSONResponse(
            body(503, FRIENDLY[503], "database_unavailable"), 503, headers={"Retry-After": "5"}
        )

    @app.exception_handler(RateLimited)
    async def limited(request: Request, exc: RateLimited) -> JSONResponse:
        detail = f"Too many requests. Please try again in {wait_text(exc.retry_after)}."
        return JSONResponse(
            body(429, detail, "rate_limited"), 429, headers={"Retry-After": str(exc.retry_after)}
        )
