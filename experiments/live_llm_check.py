"""Check query understanding against the real LLM provider.

    uv run python experiments/live_llm_check.py

This spends API quota (one request per query). Extraction has its own evaluation:
jobmatch_ai.evals.extraction_eval.
"""

import json
import time
from pathlib import Path
from typing import Any

from jobmatch_ai.config import get_settings
from jobmatch_ai.evals import results
from jobmatch_ai.evals.live import RecordingLLM
from jobmatch_ai.search.query_understanding import (
    parse_with_rules,
    understand_query,
)

QUERIES_PATH = Path("evals/data/query_understanding_cases.json")
SECONDS_BETWEEN_QUERIES = 7  # stay under the per-minute limits

# --- Query understanding -----------------------------------------------------------


def compare(parsed: dict[str, Any], expected: dict[str, Any]) -> list[str]:
    """Names of the fields that differ from the expected filters."""

    def same(got: Any, want: Any) -> bool:
        if isinstance(want, list):
            return sorted(map(str.lower, got)) == sorted(map(str.lower, want))
        return bool(got == want)

    return [name for name, want in expected.items() if not same(parsed[name], want)]


def check_queries() -> None:
    cases = json.loads(QUERIES_PATH.read_text())
    settings = get_settings()
    # The same limits as production search: a short timeout and no retries.
    llm = RecordingLLM(timeout=settings.query_timeout_seconds, max_retries=0)
    rows: list[dict[str, Any]] = []
    for number, case in enumerate(cases["cases"]):
        if number:
            time.sleep(SECONDS_BETWEEN_QUERIES)
        understood = understand_query(case["query"], llm)
        rules = parse_with_rules(case["query"]).model_dump()
        parsed = understood.parsed.model_dump()
        rows.append(
            {
                "query": case["query"],
                "method": understood.method,
                "seconds": llm.calls[-1]["seconds"],
                "input_tokens": understood.usage.input_tokens,
                "output_tokens": understood.usage.output_tokens,
                "llm": parsed if understood.method == "llm" else None,
                "llm_wrong": compare(parsed, case["expected"]),
                "rules": rules,
                "rules_wrong": compare(rules, case["expected"]),
            }
        )
    report = results.stamp(
        "llm_queries",
        model=llm.model,
        timeout_seconds=settings.query_timeout_seconds,
        labels_by=cases["labels_by"],
        human_reviewed=cases["human_reviewed"],
        calls=llm.calls,
        http=llm.http,
        queries=rows,
    )
    lines = [
        f"# Live query understanding check: {report['generated_at']}",
        "",
        f"Model `{llm.model}`, {settings.query_timeout_seconds:g} s timeout, no retries. "
        f"{len(rows)} hand-picked queries: a smoke test, not an accuracy estimate. The expected "
        "filters were written by an AI assistant before the run and **not reviewed by a human**.",
        "",
    ]
    lines += results.table(
        ["Query", "Parsed by", "Seconds", "Tokens", "LLM: wrong fields", "Rules: wrong fields"],
        [
            [
                row["query"],
                row["method"],
                row["seconds"],
                row["input_tokens"] + row["output_tokens"],
                ", ".join(row["llm_wrong"]) or "none",
                ", ".join(row["rules_wrong"]) or "none",
            ]
            for row in rows
        ],
    )
    print(json.dumps(report, indent=1, default=str))
    print("saved", results.save(report, "\n".join(lines) + "\n"))


if __name__ == "__main__":
    check_queries()
