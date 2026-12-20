# JobMatch AI

A job search and recommendation system built on PostgreSQL, pgvector and
FastAPI. It is being built in phases. **So far it has the application
foundation and the database layer; there is no job data, search,
recommendation or machine learning yet.**

| Phase | Scope | Status |
|---|---|---|
| 0 | Project setup, configuration, logging, health check | Done |
| 1 | PostgreSQL schema, migrations, SQL queries | Done |
| 2 | Job collection, cleaning, deduplication, skill extraction, embeddings | Planned |
| 3 | Full-text, vector and hybrid search, reranking | Planned |
| 4 | Résumé parsing, profiles, recommendations | Planned |
| 5 | Tool-using agent | Planned |
| 6 | Authentication and web interface | Planned |
| 7 | Evaluation | Planned |
| 8 | CI/CD, deployment, monitoring | Planned |
| 9 | Learning-to-rank, if enough labelled data exists | Planned |

## Run it locally

You need [uv](https://docs.astral.sh/uv/) and Docker.

```bash
uv sync                          # install Python 3.12 and the locked dependencies
docker compose up -d db --wait   # start PostgreSQL 17 with pgvector
uv run alembic upgrade head      # create the tables
uv run uvicorn jobmatch_ai.api.app:app --reload
```

Then open <http://localhost:8000/docs>, or check the two status endpoints:

- `/health` returns 200 while the process is running. It never touches the database.
- `/ready` returns 200 when the database answers and 503 when it doesn't.

The defaults work without a `.env` file. To change them, copy `.env.example` to `.env`.

`docker compose down` stops the database and keeps its data.

## Run the checks

```bash
export JOBMATCH_TEST_DATABASE_URL=postgresql+psycopg://jobmatch:jobmatch@localhost:5432/jobmatch_test
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy src tests
uv run alembic check             # fails if models and migrations differ
```

The test run drops and recreates `jobmatch_test`. It refuses any database whose
name doesn't end in `_test`. Without the variable, the database tests are skipped.

## Layout

```text
src/jobmatch_ai/
  config.py            settings from JOBMATCH_* environment variables
  logging_config.py    JSON logs with a request ID on every line
  api/                 FastAPI app, middleware, dependencies
  db/
    models.py          all tables, constraints and indexes
    session.py         engine and one session per request
    queries.py, sql/   hand-written SQL queries and their loader
    migrations/        Alembic migrations
tests/                 unit tests, and database tests against real PostgreSQL
docs/                  schema design and SQL query explanations
```

Read [docs/schema.md](docs/schema.md) for the design decisions and
[docs/queries.md](docs/queries.md) for the SQL.

## Origin and AI assistance

This is a phase-by-phase reconstruction of my earlier project,
[jobmatch](https://github.com/srinidhireddychittedi-bit/jobmatch). Much of the
code is adapted from it, and the Phase 1 database schema is the same. Both
projects were developed with substantial help from Claude, an AI coding assistant.
