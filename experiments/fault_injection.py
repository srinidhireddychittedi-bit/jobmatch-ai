"""Do the tests notice when something breaks? Inject one fault at a time and count failures.

    JOBMATCH_TEST_DATABASE_URL=... uv run python experiments/fault_injection.py

For each fault the whole relevant test set runs with that fault applied in memory (nothing on
disk changes), then the quality gate runs. A fault that no test notices is a gap in the
tests. Offline: no LLM call, no model download.

It doubles as a pytest plugin: `FAULT=no_vector pytest -p fault_injection` (with this folder on
PYTHONPATH) applies the fault before the tests run.
"""

import os
import subprocess
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

TESTS = [
    "tests/test_search.py", "tests/test_search_units.py", "tests/test_targeted_regressions.py",
    "tests/test_recommendations.py", "tests/test_recommendation_units.py", "tests/test_agent.py",
    "tests/test_agent_injection.py", "tests/test_agent_reliability.py",
    "tests/test_agent_units.py", "tests/test_agent_eval_checks.py",
    "tests/test_phase7c_evaluation.py", "tests/test_regression.py",
]  # fmt: skip
FAULTS = {
    "no_keyword": "keyword (full-text) retrieval returns nothing",
    "no_vector": "vector retrieval returns nothing",
    "rrf_k0": "RRF without the constant k: 1/rank",
    "rrf_max": "RRF takes the better rank instead of the sum",
    "rrf_rank_sum": "fusion adds raw ranks",
    "rrf_concat": "keyword list, then vector list, no fusion",
    "filters_ignored": "search ignores every user filter",
    "remote_filter_ignored": "search ignores the remote filter",
    "salary_filter_ignored": "search ignores the salary filter",
    "missing_as_zero": "an unknown recommendation feature counts as 0",
    "missing_as_one": "an unknown recommendation feature counts as 1",
    "guard_off": "the agent's write guard allows everything",
}


def _rrf(step: Callable[[float, int, int], float]) -> Callable[..., Any]:
    from jobmatch_ai.search.retrieval import RRF_K, Candidate

    def fused(fulltext: Sequence[int], vector: Sequence[int], k: int = RRF_K) -> list[Candidate]:
        found: dict[int, Candidate] = {}
        for which, items in (("fulltext_rank", fulltext), ("vector_rank", vector)):
            for rank, job in enumerate(items, start=1):
                candidate = found.setdefault(job, Candidate(job, 0.0))
                setattr(candidate, which, rank)
                candidate.score = step(candidate.score, rank, k)
        return sorted(found.values(), key=lambda c: (-c.score, c.job_id))

    return fused


def _concat(fulltext: Sequence[int], vector: Sequence[int], k: int = 60) -> list[Any]:
    from jobmatch_ai.search.retrieval import Candidate

    order = list(dict.fromkeys([*fulltext, *vector]))
    return [Candidate(job, 1.0 / position) for position, job in enumerate(order, start=1)]


def apply(name: str) -> None:
    from jobmatch_ai.agent import guard, tools
    from jobmatch_ai.recommendations import service as recommendations
    from jobmatch_ai.search import filters, retrieval, service

    original_filters = filters.filter_conditions

    def ignore(field: str | None) -> Callable[..., Any]:
        def conditions(chosen: Any, now: Any) -> Any:
            if field is None:
                return filters.base_conditions()
            empty: list[str] | None = None if field == "salary_floor" else []
            return original_filters(chosen.model_copy(update={field: empty}), now)

        return conditions

    def missing(value: float) -> Callable[..., dict[str, float]]:
        def contributions(values: Any, weights: dict[str, float], typical: Any = None) -> Any:
            return {n: w * (value if values.get(n) is None else values[n])
                    for n, w in weights.items()}  # fmt: skip

        return contributions

    def allow(*args: Any, **kwargs: Any) -> Any:
        return guard.Decision(True)

    def fusion(replacement: Callable[..., Any]) -> list[tuple[Any, str, Any]]:
        return [(service, "reciprocal_rank_fusion", replacement),
                (retrieval, "reciprocal_rank_fusion", replacement)]  # fmt: skip

    patches: dict[str, list[tuple[Any, str, Any]]] = {
        "no_keyword": [(service, "fulltext_ids", lambda *a, **k: [])],
        "no_vector": [(service, "vector_ids", lambda *a, **k: [])],
        "rrf_k0": fusion(_rrf(lambda s, r, k: s + 1 / r)),
        "rrf_max": fusion(_rrf(lambda s, r, k: max(s, 1 / (k + r)))),
        "rrf_rank_sum": fusion(_rrf(lambda s, r, k: s - r)),
        "rrf_concat": fusion(_concat),
        "filters_ignored": [(service, "filter_conditions", ignore(None))],
        "remote_filter_ignored": [(service, "filter_conditions", ignore("remote_types"))],
        "salary_filter_ignored": [(service, "filter_conditions", ignore("salary_floor"))],
        "missing_as_zero": [(recommendations, "contributions", missing(0.0))],
        "missing_as_one": [(recommendations, "contributions", missing(1.0))],
        "guard_off": [(tools, "_check_job", lambda *a, **k: None),
                      (guard, "memory", allow), (guard, "preference_change", allow)],
    }  # fmt: skip
    for owner, attribute, value in patches[name]:
        setattr(owner, attribute, value)


def pytest_configure(config: Any) -> None:
    if fault := os.environ.get("FAULT"):
        apply(fault)


def _run(command: list[str], fault: str) -> str:
    environment = {**os.environ, "FAULT": fault, "PYTHONPATH": str(Path(__file__).parent)}
    done = subprocess.run(command, capture_output=True, text=True, env=environment, check=False)
    return done.stdout


def main() -> None:
    pytest = [sys.executable, "-m", "pytest", "-p", "fault_injection", "-o", "addopts=-q", *TESTS]
    gate_code = (
        "import fault_injection, os, sys; fault_injection.apply(os.environ['FAULT']); "
        "from jobmatch_ai.evals import regression; sys.exit(regression.main(['run']))"
    )
    gate = [sys.executable, "-c", gate_code]
    print(f"no fault: {_run(pytest, '').strip().splitlines()[-1]}")
    print("| Fault | Tests that fail | Gate thresholds that fail |")
    print("|---|---|---|")
    for name, description in FAULTS.items():
        tests = _run(pytest, name).strip().splitlines()[-1]
        failed = tests.split(" failed")[0] if " failed" in tests else "0"
        gate_failures = _run(gate, name).count("FAIL ")
        print(f"| {description} (`{name}`) | {failed} | {gate_failures} |")


if __name__ == "__main__":
    main()
