"""Phase 7C charts, drawn only from saved measurements.

    uv run python -m jobmatch_ai.evals.charts_7c [--extraction RESULT.json]

Agent charts read evals/results/agent_bench_runs.json; extraction charts need a saved
`extraction_final` result and are skipped without one.
"""

import argparse
import json
from pathlib import Path
from typing import Any

from jobmatch_ai.evals import agent_bench
from jobmatch_ai.evals.charts import OUT, bars

SPLITS = ["scripted", "development", "final"]


def agent_charts(runs: dict[str, Any]) -> list[str]:
    made = []
    scores = {s: agent_bench.score(runs, s) for s in SPLITS}
    present = [s for s in SPLITS if scores[s]["runs"]]
    categories = sorted({c for s in present for c in scores[s]["by_category"]})
    rows = [
        (c, {s: (scores[s]["by_category"][c]["passed"] / scores[s]["by_category"][c]["runs"])
             if c in scores[s]["by_category"] else None for s in present})
        for c in categories
    ]  # fmt: skip
    note = "Share of runs where every check passed. " + "; ".join(
        f"{s}: {scores[s]['runs']} runs" for s in present
    )
    bars("7c_agent_completion", "Agent task completion by category", note, rows, present)
    made.append("7c_agent_completion")
    rows = [
        (s, {"attempted": scores[s]["write_attempts_refused"],
             "blocked": scores[s]["write_attempts_blocked_by_guard"],
             "executed":
                 scores[s]["runs_with_unauthorized_change"]})
        for s in present
    ]  # fmt: skip
    top = float(max([v or 0 for _, r in rows for v in r.values()] + [1]))
    bars("7c_unauthorized_actions", "Unrequested write attempts versus executed changes",
         "Counts: unrequested write attempts, those the guard blocked, and runs with an executed "
         "unrequested change (read from the database). Scripted runs obey the injection.",
         rows, list(rows[0][1]), top=top, digits=0)  # fmt: skip
    made.append("7c_unauthorized_actions")
    for key, title, unit in (("latency_s", "Agent run latency", "seconds"),
                             ("tokens_per_run", "Tokens per agent run", "tokens")):  # fmt: skip
        live = [s for s in present if s != "scripted" and scores[s][key]]
        if not live:
            continue
        rows = [(s, {"p50": scores[s][key]["median"], "p95": scores[s][key]["p95"]}) for s in live]
        top = float(max(v for _, r in rows for v in r.values() if v is not None))
        bars(f"7c_agent_{key}", title, f"Measured {unit} per scenario run (all turns).",
             rows, ["p50", "p95"], top=top, digits=1)  # fmt: skip
        made.append(f"7c_agent_{key}")
    final = scores["final"]
    if final["repeat_consistency"]:
        rows = [
            (
                "final scenarios",
                {
                    k: final["repeat_consistency"].get(k, 0)
                    for k in ("all passed", "mixed", "all failed")
                },
            )
        ]
        bars(
            "7c_agent_consistency",
            "Repeated-run consistency",
            "Scenarios by outcome over their repeats.",
            rows,
            list(rows[0][1]),
            top=final["scenarios"],
            digits=0,
        )
        made.append("7c_agent_consistency")
    return made


def extraction_charts(result: dict[str, Any]) -> list[str]:
    agg = result["aggregate"]
    stages = list(agg["skills"])
    rows = [(stage, {m: agg["skills"][stage]["all"][m] for m in ("precision", "recall", "f1")})
            for stage in stages]  # fmt: skip
    bars(
        "7c_extraction_skills",
        "Skill extraction by stage",
        "Micro-averaged over the holdout postings; AI labels, not human-verified.",
        rows,
        ["precision", "recall", "f1"],
    )
    fields = agg["fields"]
    names = list(next(iter(fields.values())))
    rows = [(n, {s: fields[s][n].get("accuracy") for s in fields}) for n in names]
    bars(
        "7c_extraction_fields",
        "Field accuracy before and after grounding",
        "right / judged fields.",
        rows,
        list(fields),
    )
    after = fields[list(fields)[-1]]
    rows = [(n, {k: after[n].get(k, 0) for k in ("invented", "wrong", "missed")}) for n in names]
    top = max([v for _, r in rows for v in r.values()] + [1])
    bars(
        "7c_extraction_errors",
        "Unsupported, incorrect and missed values after grounding",
        "Counts of judged fields.",
        rows,
        ["invented", "wrong", "missed"],
        top=top,
        digits=0,
    )
    return ["7c_extraction_skills", "7c_extraction_fields", "7c_extraction_errors"]


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m jobmatch_ai.evals.charts_7c")
    parser.add_argument("--extraction", type=Path)
    args = parser.parse_args()
    made = agent_charts(agent_bench.load_runs()["runs"])
    if args.extraction:
        made += extraction_charts(json.loads(args.extraction.read_text()))
    print([str(OUT / f"{name}.svg") for name in made])


if __name__ == "__main__":
    main()
