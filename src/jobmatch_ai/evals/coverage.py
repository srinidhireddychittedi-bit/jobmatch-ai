"""How much of the index the ranking can actually use: a dated snapshot, no API calls.

    uv run python -m jobmatch_ai.evals.coverage

Counts visible active jobs (not duplicates) with each kind of data, the backfill's progress,
and whether any reserved test posting was extracted (it must stay 0). Phase 7B compares
recommendation quality before and after the backfill; these snapshots say how much changed.
"""

import json
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from jobmatch_ai.config import get_settings
from jobmatch_ai.db.session import get_engine
from jobmatch_ai.evals import backfill, results

_VISIBLE = "FROM jobs AS j WHERE j.status = 'active' AND j.duplicate_of_id IS NULL"
_SKILL = "EXISTS (SELECT 1 FROM job_skills AS s WHERE s.job_id = j.id{})"
MEASURES = {
    "active jobs": "TRUE",
    "embedded": "EXISTS (SELECT 1 FROM job_embeddings AS e"
    " WHERE e.job_id = j.id AND e.model_name = :model)",
    "LLM extracted (current text)": "j.extraction_hash = j.content_hash",
    "LLM extracted (older text)": "j.extraction_hash IS NOT NULL"
    " AND j.extraction_hash <> j.content_hash",
    "with required skills": _SKILL.format(" AND s.required"),
    "with preferred skills": _SKILL.format(" AND NOT s.required"),
    "with any skill": _SKILL.format(""),
    "no salary": "j.salary_min IS NULL AND j.salary_max IS NULL",
    "no seniority": "j.seniority IS NULL",
    "remote type unknown": "j.remote_type IS NULL",
    "employment type unknown": "j.employment_type IS NULL",
    "no location": "j.location IS NULL",
}


def measure(session: Session) -> dict[str, Any]:
    model = get_settings().embedding_model
    counts = {
        name: session.scalar(
            text(f"SELECT count(*) {_VISIBLE} AND ({condition})"), {"model": model}
        )
        for name, condition in MEASURES.items()
    }
    by_source = session.execute(
        text(
            "SELECT s.name, count(*), count(*) FILTER (WHERE j.extraction_hash IS NOT NULL) "
            "FROM jobs AS j JOIN sources AS s ON s.id = j.source_id "
            "WHERE j.status = 'active' AND j.duplicate_of_id IS NULL GROUP BY s.name ORDER BY 1"
        )
    ).all()
    runs = session.execute(
        text("SELECT status, count(*), coalesce(sum(failed), 0) FROM ingest_runs GROUP BY 1")
    ).all()
    jobs = backfill.active_jobs(session)
    reserved = backfill.held_out()
    plan = json.loads(backfill.PLAN_PATH.read_text())["postings"]
    return {
        "counts": counts,
        "by_source": [{"source": s, "active": a, "extracted": e} for s, a, e in by_source],
        "ingest_runs": [{"status": s, "runs": n, "failed_postings": f} for s, n, f in runs],
        "backfill": {
            "plan": len(plan),
            "left": len(backfill.pending(session)),
            "max_per_day": backfill.MAX_PER_DAY,
        },
        "reserved_postings": len(reserved),
        "reserved_extracted": sum(
            1 for key in reserved if key in jobs and jobs[key][1].extraction_hash is not None
        ),
    }


def to_markdown(report: dict[str, Any]) -> str:
    total = report["counts"]["active jobs"] or 1
    rows = [[name, n, f"{100 * n / total:.1f}%"] for name, n in report["counts"].items()]
    lines = [
        f"# Data coverage: {report['generated_at']}",
        "",
        f"Commit `{report['commit']}`, dataset `{report['dataset_version']}`. Visible active "
        "jobs, duplicates left out.",
        "",
        *results.table(["Measure", "Jobs", "Share"], rows),
        "",
        *results.table(
            ["Source", "Active", "LLM extracted"],
            [[r["source"], r["active"], r["extracted"]] for r in report["by_source"]],
        ),
        "",
        *results.table(
            ["Ingest runs", "Runs", "Failed postings"],
            [[r["status"], r["runs"], r["failed_postings"]] for r in report["ingest_runs"]],
        ),
        "",
        f"Backfill: {report['backfill']['plan'] - report['backfill']['left']} of "
        f"{report['backfill']['plan']} planned postings extracted, at most "
        f"{report['backfill']['max_per_day']} a day. Reserved test postings: "
        f"{report['reserved_postings']}, of which extracted: {report['reserved_extracted']}.",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    with Session(get_engine()) as session:
        report = results.stamp(
            "coverage", dataset_version=results.dataset_version(session), **measure(session)
        )
    print("wrote", results.save(report, to_markdown(report)))


if __name__ == "__main__":
    main()
