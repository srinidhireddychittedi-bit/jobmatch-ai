"""Checks a running production-like stack through its only open port (docs/deploy.md).

  python3 scripts/smoke_test.py http://127.0.0.1:8480

Standard library only, so it runs on any machine with Python 3.12. It creates fictional
accounts (smoke-...@example.com), and deletes the main one again at the end. It never calls
an LLM: run the stack with JOBMATCH_LLM_PROVIDER=none. Exit code 0 if every check passed.
"""

import json
import sys
import time
import urllib.error
import urllib.request
from typing import Any

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8480").rstrip("/")
ORIGIN = BASE
PASSWORD = "a fictional smoke password"
failures: list[str] = []


def call(method: str, path: str, body: Any = None, cookie: str = "",
         headers: dict[str, str] | None = None) -> tuple[int, dict[str, str], bytes]:  # fmt: skip
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(BASE + path, data=data, method=method)
    request.add_header("Origin", ORIGIN)
    if data is not None:
        request.add_header("Content-Type", "application/json")
    if cookie:
        request.add_header("Cookie", cookie)
    for name, value in (headers or {}).items():
        request.add_header(name, value)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, _lower(response.headers), response.read()
    except urllib.error.HTTPError as error:
        return error.code, _lower(error.headers), error.read()


def _lower(headers: Any) -> dict[str, str]:
    """Header names in lower case; several Set-Cookie headers joined with a comma."""
    joined: dict[str, str] = {}
    for name, value in headers.items():
        key = name.lower()
        joined[key] = f"{joined[key]}, {value}" if key in joined else value
    return joined


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"{'ok  ' if ok else 'FAIL'} {name}{f': {detail}' if detail and not ok else ''}")
    if not ok:
        failures.append(name)


def session_cookie(headers: dict[str, str]) -> str:
    # Secure cookies aren't sent back over http by most clients; this sends it by hand.
    raw = headers.get("set-cookie", "")
    for part in raw.split(","):
        if "jobmatch_session=" in part:
            return part.strip().split(";")[0]
    return ""


def main() -> int:
    status, _, body = call("GET", "/api/health")
    check("health through proxy, web and api", status == 200 and b'"production"' in body,
          body.decode()[:200])  # fmt: skip
    status, _, body = call("GET", "/api/ready")
    ready = json.loads(body) if status == 200 else {}
    check("ready: database up, LLM reported", ready.get("database") == "up"
          and ready.get("llm") in {"disabled", "configured"}, body.decode()[:200])  # fmt: skip

    status, lower, page = call("GET", "/login")
    check("login page served", status == 200 and b"<html" in page.lower())
    check(
        "page has a nonce content security policy",
        "nonce-" in lower.get("content-security-policy", ""),
    )
    check(
        "server header hidden",
        "server" not in lower and "x-powered-by" not in lower,
        str({k: v for k, v in lower.items() if k in ("server", "x-powered-by")}),
    )
    _, lower, _ = call("GET", "/api/health")
    check(
        "api security headers survive the proxies",
        lower.get("x-content-type-options") == "nosniff"
        and lower.get("content-security-policy", "").startswith("default-src 'none'"),
    )

    stamp = int(time.time())
    email = f"smoke-{stamp}@example.com"
    status, headers, body = call("POST", "/api/auth/register",
                                 {"email": email, "password": PASSWORD})  # fmt: skip
    cookie = session_cookie(headers)
    check("register", status == 201 and bool(cookie), f"{status} {body[:200]!r}")
    check("session cookie is Secure, HttpOnly, SameSite=Strict",
          all(flag in headers.get("set-cookie", "")
              for flag in ("Secure", "HttpOnly", "SameSite=strict")))  # fmt: skip
    status, _, body = call("GET", "/api/auth/me", cookie=cookie)
    check("signed in", status == 200 and email.encode() in body)

    status, _, body = call("POST", "/api/search", {"query": "python developer"}, cookie=cookie)
    check("search works (empty index is fine)", status == 200 and b'"results"' in body,
          f"{status} {body[:200]!r}")  # fmt: skip

    status, _, body = call("POST", "/api/auth/logout", cookie=cookie,
                           headers={"Origin": "https://evil.example"})  # fmt: skip
    check("cross-site change refused", status == 403 and b"cross_site" in body)

    status, headers, body = call("GET", "/api/me/export", cookie=cookie)
    check("data export", status == 200 and json.loads(body)["account_email"] == email
          and "attachment" in (headers.get("content-disposition") or ""))  # fmt: skip

    confirmed = {"password": PASSWORD, "confirmation": "DELETE"}
    status, _, _ = call("POST", "/api/me/account/delete", confirmed, cookie=cookie)
    check("account deleted", status == 204)
    status, _, _ = call("GET", "/api/auth/me", cookie=cookie)
    check("deleted account's session no longer works", status == 401)

    # The proxy sets X-Forwarded-For itself, so a client can't escape a per-address limit by
    # inventing addresses: registrations are limited to 10 per hour per address.
    codes = []
    for i in range(11):
        status, _, _ = call("POST", "/api/auth/register",
                            {"email": f"smoke-{stamp}-{i}@example.com", "password": PASSWORD},
                            headers={"X-Forwarded-For": f"198.51.100.{i + 1}"})  # fmt: skip
        codes.append(status)
    check("spoofed X-Forwarded-For doesn't bypass the address limit", 429 in codes,
          str(codes))  # fmt: skip

    print(f"\n{'all checks passed' if not failures else f'{len(failures)} failed'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
