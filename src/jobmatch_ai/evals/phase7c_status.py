"""Progress of the Phase 7C confirmatory runs, and the next command to type.

    uv run python -m jobmatch_ai.evals.phase7c_status

Reads only the two checkpoint files; it sends nothing to any provider.
"""

import json
from datetime import UTC, datetime
from typing import Any

from jobmatch_ai.evals import agent_bench, extraction_final

HOLDOUT = 60
REPEATS = 3
DAILY_REQUESTS = 100  # Groq free tier for openai/gpt-oss-20b, as observed
EXTRACT = "uv run python -m jobmatch_ai.evals.extraction_final run --max-requests 70 --reserve 10"
AGENT = ("uv run python -m jobmatch_ai.evals.agent_bench run --split final --repeats 3 "
         "--max-requests 80 --reserve 10")  # fmt: skip
FINISH = ("uv run python -m jobmatch_ai.evals.run --suite extraction_final && "
          "uv run python -m jobmatch_ai.evals.agent_bench report")  # fmt: skip


def _load(path: Any) -> dict[str, Any]:
    return json.loads(path.read_text()) if path.exists() else {}


def report(today: str | None = None) -> dict[str, Any]:
    today = today or datetime.now(UTC).date().isoformat()
    answers = _load(extraction_final.CHECKPOINT).get("answers", {})
    runs = _load(agent_bench.CHECKPOINT).get("runs", {})
    finals = {k: r for k, r in runs.items() if r.get("split") == "final"}
    scenarios = sum(1 for s in json.loads(agent_bench.SCENARIOS.read_text())["scenarios"]
                    if s["split"] == "final")  # fmt: skip
    requests_today = sum(len(a.get("calls", [])) for a in answers.values()
                         if str(a.get("at", "")).startswith(today))  # fmt: skip
    requests_today += sum(r.get("provider_requests", 0) for r in runs.values()
                          if str(r.get("at", "")).startswith(today))  # fmt: skip
    tokens = sum((a.get("input_tokens") or 0) + (a.get("output_tokens") or 0)
                 for a in answers.values())  # fmt: skip
    tokens += sum(r.get("input_tokens", 0) + r.get("output_tokens", 0) for r in finals.values())
    errors = sum(1 for a in answers.values() if a.get("error"))
    if len(answers) < HOLDOUT:
        step = EXTRACT
    elif len(finals) < scenarios * REPEATS:
        step = AGENT
    else:
        step = FINISH
    return {
        "extraction": f"{len(answers)} of {HOLDOUT} postings answered ({errors} invalid outputs)",
        "agent_final": f"{len(finals)} of {scenarios * REPEATS} runs "
        f"({sum(r['passed'] for r in finals.values())} passed)",
        "requests_logged_today_utc": requests_today,
        "daily_limit": DAILY_REQUESTS,
        "tokens_used_so_far": tokens,
        "next_command": step,
    }


def main() -> None:
    for key, value in report().items():
        print(f"{key:28} {value}")
    print("Groq's own count also includes any other use of the same key today.")


if __name__ == "__main__":
    main()
