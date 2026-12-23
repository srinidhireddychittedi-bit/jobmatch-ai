"""Checks a running portfolio demonstration through its only open port (docs/demo-mode.md).

  python3 scripts/demo_smoke_test.py http://127.0.0.1:8481

The stack runs with JOBMATCH_DEMO_MODE=true and JOBMATCH_JOB_SOURCES='["demo"]', and the
synthetic jobs are loaded (python -m jobmatch_ai.demo seed). Standard library only. Exit code 0
if every check passed.
"""

import json
import sys
import urllib.error
import urllib.request
from typing import Any

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8481").rstrip("/")
failures: list[str] = []


def call(method: str, path: str, body: Any = None) -> tuple[int, dict[str, str], bytes]:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(BASE + path, data=data, method=method)
    request.add_header("Origin", BASE)
    if data is not None:
        request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return (
                response.status,
                {k.lower(): v for k, v in response.headers.items()},
                response.read(),
            )
    except urllib.error.HTTPError as error:
        return error.code, {k.lower(): v for k, v in error.headers.items()}, error.read()


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"{'ok  ' if ok else 'FAIL'} {name}{f': {detail}' if detail and not ok else ''}")
    if not ok:
        failures.append(name)


def main() -> int:
    status, _, body = call("GET", "/api/ready")
    check("ready, without an LLM", status == 200 and json.loads(body).get("llm") == "disabled",
          body.decode()[:200])  # fmt: skip
    status, _, body = call("GET", "/api/config")
    demo = status == 200 and json.loads(body).get("demo_mode") is True
    check("the API says it is the demonstration", demo, body.decode()[:200])

    status, headers, page = call("GET", "/")
    check("home page shows the demonstration banner",
          status == 200 and b"Portfolio demonstration." in page)  # fmt: skip
    check("pages ask not to be indexed", headers.get("x-robots-tag") == "noindex, nofollow")
    check("pages keep their nonce policy", "nonce-" in headers.get("content-security-policy", ""))
    _, headers, _ = call("GET", "/api/health")
    check("API answers ask not to be indexed", headers.get("x-robots-tag") == "noindex, nofollow")
    status, _, body = call("GET", "/robots.txt")
    check("robots.txt disallows everything", status == 200 and b"Disallow: /" in body)

    status, _, body = call("POST", "/api/search", {"query": "payments"})
    results = json.loads(body).get("results", []) if status == 200 else []
    synthetic = bool(results) and all(r["source"] == "demo" for r in results)
    check("search finds synthetic jobs only", synthetic, body.decode()[:200])
    if results:
        status, _, body = call("GET", f"/api/jobs/{results[0]['id']}")
        check("job page works and says it is fictional",
              status == 200 and b"Fictional posting" in body)  # fmt: skip

    for method, path in [("POST", "/api/auth/register"), ("POST", "/api/auth/login"),
                         ("POST", "/api/me/resume"), ("GET", "/api/me/export"),
                         ("GET", "/api/agent/sessions"), ("GET", "/api/memories"),
                         ("GET", "/api/admin/stats"),
                         ("GET", "/api/docs"), ("GET", "/api/openapi.json")]:  # fmt: skip
        status, _, body = call(method, path, {} if method == "POST" else None)
        check(f"refused: {method} {path}", status == 403 and b"demo_mode" in body,
              f"{status} {body[:120]!r}")  # fmt: skip

    status, _, body = call("GET", "/api/demo/walkthrough")
    steps = json.loads(body).get("steps", []) if status == 200 else []
    check("recorded walkthrough served", len(steps) == 9, f"{status}, {len(steps)} steps")

    print(f"\n{'all checks passed' if not failures else f'{len(failures)} failed'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
