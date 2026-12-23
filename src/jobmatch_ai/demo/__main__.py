"""Command line for the demonstration (docs/demo-mode.md).

python -m jobmatch_ai.demo seed
    Load the synthetic jobs into the configured database (JOBMATCH_DATABASE_URL). Refuses a
    database with user accounts.

python -m jobmatch_ai.demo record --database-url URL --commit SHA
    Record the walkthrough into src/jobmatch_ai/demo/walkthrough.json and
    docs/demo/walkthrough.md. URL must name an empty, migrated database; everything the
    recording writes is rolled back at the end. Contacts no LLM provider.
"""

import argparse
import json
import sys
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from jobmatch_ai.config import get_settings
from jobmatch_ai.db.models import Job, User
from jobmatch_ai.db.session import get_engine, make_engine
from jobmatch_ai.demo import WALKTHROUGH
from jobmatch_ai.demo.seed import SeedRefused, seed_jobs
from jobmatch_ai.demo.walkthrough import markdown, record
from jobmatch_ai.llm.factory import make_embedder, make_reranker
from jobmatch_ai.logging_config import configure_logging


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m jobmatch_ai.demo")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("seed", help="load the synthetic jobs")
    rec = commands.add_parser("record", help="record the walkthrough (scripted model)")
    rec.add_argument("--database-url", required=True, help="an empty, migrated database")
    rec.add_argument("--commit", required=True, help="the commit being recorded")
    rec.add_argument("--out", type=Path, default=WALKTHROUGH)
    rec.add_argument("--markdown", type=Path, default=Path("docs/demo/walkthrough.md"))
    args = parser.parse_args(argv)
    settings = get_settings()
    configure_logging(settings.log_level)

    if args.command == "seed":
        with Session(get_engine()) as session:
            try:
                counts = seed_jobs(session, make_embedder(settings))
            except SeedRefused as exc:
                parser.error(str(exc))
            session.commit()
        print(json.dumps(counts))
        return 0

    engine = make_engine(args.database_url)
    with engine.connect() as connection:
        outer = connection.begin()
        # Commits inside only release savepoints; the rollback below removes everything.
        session = Session(bind=connection, join_transaction_mode="create_savepoint")
        try:
            for model in (Job, User):
                if session.scalar(select(func.count()).select_from(model)):
                    parser.error("record needs an empty, migrated database (no jobs, no users)")
            recorded = record(session, make_embedder(settings), make_reranker(settings),
                              commit=args.commit)  # fmt: skip
        finally:
            session.close()
            outer.rollback()
    engine.dispose()
    args.out.write_text(json.dumps(recorded, indent=1, ensure_ascii=False, default=str) + "\n")
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.write_text(markdown(recorded) + "\n")
    print(f"recorded {len(recorded['steps'])} steps to {args.out} and {args.markdown}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
