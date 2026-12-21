"""The coverage snapshot counts what the database holds, and nothing reserved."""

from sqlalchemy.orm import Session

from jobmatch_ai.evals import coverage
from tests.factories import make_job, make_source


def test_counts_visible_active_jobs_only(db: Session) -> None:
    source = make_source(db)
    make_job(db, source, salary_max=50_000, seniority="mid", remote_type="remote")
    make_job(db, source)
    make_job(db, source, status="expired")

    report = coverage.measure(db)

    counts = report["counts"]
    assert counts["active jobs"] == 2
    assert (counts["no salary"], counts["no seniority"], counts["remote type unknown"]) == (1, 1, 1)
    assert counts["with any skill"] == counts["LLM extracted (current text)"] == 0
    assert report["reserved_extracted"] == 0
    assert "| active jobs | 2 | 100.0% |" in coverage.to_markdown(
        {"generated_at": "t", "commit": "c", "dataset_version": "d", **report}
    )
