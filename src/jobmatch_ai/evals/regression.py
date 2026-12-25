"""Quality regression checks that run in CI: no API key, no local data, no model download.

    uv run python -m jobmatch_ai.evals.regression run       # CI: exit 1 if a threshold fails
    uv run python -m jobmatch_ai.evals.regression record    # locally, when embedded text changes

Everything runs on evals/regression/fixtures.json, a small made-up world (24 postings, 17
queries, 3 profiles, 10 grounding cases, 17 scripted agent scenarios) plus a separate fusion
world (15 postings, 7 queries, reported without thresholds), in a throwaway database named by
JOBMATCH_TEST_DATABASE_URL with "_regression" added (it must end in "_test").

Embeddings: `record` runs the suite once with the real BAAI/bge-small-en-v1.5 model and saves
every vector it was asked for in evals/regression/embeddings.json. `run` replays those vectors,
so search and recommendations are measured with the real model's geometry but nothing is
downloaded. A text that wasn't recorded stops the run: the embedded text changed, so the
vectors have to be recorded again (and the change reviewed).

The agent part uses a scripted "model" (agent_bench.ScriptedChat): it measures what the
deterministic guard, the grounding of answers and the letter checks do with a given model
output, not what a real model would say. Thresholds are in evals/regression/thresholds.json,
with the evidence for each.
"""

import argparse
import base64
import json
import os
import struct
import sys
from collections.abc import Sequence
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.orm import Session

from jobmatch_ai.db.models import Company, Job, JobEmbedding, JobSkill, Source, User
from jobmatch_ai.db.session import make_engine
from jobmatch_ai.evals import agent_bench, metrics, registry, results
from jobmatch_ai.ingest.connectors.base import RawJob
from jobmatch_ai.ingest.enrich import embedding_text
from jobmatch_ai.ingest.extraction import JobExtraction, ground
from jobmatch_ai.ingest.skills import SkillMatcher, sync_vocabulary
from jobmatch_ai.llm.base import LLMResponse, Usage
from jobmatch_ai.profile.models import CandidateProfile
from jobmatch_ai.profile.store import save_profile
from jobmatch_ai.recommendations.service import rank_jobs
from jobmatch_ai.search.service import SearchRequest, SearchServices, search

FIXTURES = Path("evals/regression/fixtures.json")
EMBEDDINGS = Path("evals/regression/embeddings.json")
THRESHOLDS = Path("evals/regression/thresholds.json")
MODEL = "BAAI/bge-small-en-v1.5"
SOURCE = "regression"
K = 10
SEARCH_METHODS = ("fulltext", "vector", "hybrid")
DATASETS = ("regression_fixtures", "regression_embeddings")


# --- Embeddings: record once, replay in CI ----------------------------------------------------


def _pack(vector: Sequence[float]) -> str:
    return base64.b64encode(struct.pack(f"<{len(vector)}f", *vector)).decode()


def _unpack(data: str) -> list[float]:
    raw = base64.b64decode(data)
    return list(struct.unpack(f"<{len(raw) // 4}f", raw))


class RecordingEmbedder:
    """The real embedder, keeping every text and vector it produced."""

    def __init__(self, inner: Any) -> None:
        self.inner, self.model_name, self.dim = inner, inner.model_name, inner.dim
        self.seen: dict[str, str] = {}

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        vectors: list[list[float]] = self.inner.embed_documents(texts)
        for item, vector in zip(texts, vectors, strict=True):
            self.seen[f"doc:{item}"] = _pack(vector)
        return [_unpack(self.seen[f"doc:{t}"]) for t in texts]  # the float32 values replayed

    def embed_query(self, query: str) -> list[float]:
        self.seen[f"query:{query}"] = _pack(self.inner.embed_query(query))
        return _unpack(self.seen[f"query:{query}"])


class LookupEmbedder:
    """Recorded vectors only. An unknown text is an error, never a made-up vector."""

    def __init__(self, path: Path = EMBEDDINGS) -> None:
        content = json.loads(path.read_text())
        self.model_name, self.dim = content["model"], content["dim"]
        self.vectors: dict[str, str] = content["vectors"]

    def _get(self, key: str) -> list[float]:
        if key not in self.vectors:
            raise KeyError(f"no recorded vector for {key[:80]!r}: run `regression record`")
        return _unpack(self.vectors[key])

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._get(f"doc:{t}") for t in texts]

    def embed_query(self, query: str) -> list[float]:
        return self._get(f"query:{query}")


class LetterScript(agent_bench.ScriptedChat):
    """ScriptedChat that also answers the cover-letter request with a fixed draft."""

    def __init__(self, script: list[Any], letter: str | None) -> None:
        super().__init__(script)
        self.letter = letter

    def complete(self, *args: Any, **kwargs: Any) -> LLMResponse:
        if self.letter is None:
            return super().complete(*args, **kwargs)  # type: ignore[no-any-return]
        return LLMResponse(json.dumps({"letter": self.letter}), Usage(), self.model)


# --- The throwaway database -------------------------------------------------------------------


def database_url() -> str:
    base = os.environ.get("JOBMATCH_TEST_DATABASE_URL")
    if not base:
        raise SystemExit("set JOBMATCH_TEST_DATABASE_URL (a database whose name ends in _test)")
    url = make_url(base)
    name = f"{url.database}_regression".replace("_test_regression", "_regression_test")
    if not name.endswith("_test"):
        raise SystemExit(f"the regression database must end in _test, got {name!r}")
    return url.set(database=name).render_as_string(hide_password=False)


def fresh_database(url: str) -> None:
    """Drop, create and migrate: the checks start from the same empty schema every time."""
    parsed = make_url(url)
    admin = create_engine(parsed.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f'DROP DATABASE IF EXISTS "{parsed.database}" WITH (FORCE)'))
        connection.execute(text(f'CREATE DATABASE "{parsed.database}"'))
    admin.dispose()
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")


def load_corpus(session: Session, embedder: Any, fixture: dict[str, Any]) -> dict[str, int]:
    """The made-up postings, embedded from the same text ingestion embeds."""
    now = datetime.fromisoformat(fixture["now"])
    source = Source(name=SOURCE, base_url="https://regression.example")
    session.add(source)
    session.flush()
    matcher = SkillMatcher(session)
    ids = {}
    for key, job in fixture["jobs"].items():
        company = Company(name=job["company"], normalized_name=f"{SOURCE}-{key}")
        session.add(company)
        session.flush()
        row = Job(
            source_id=source.id, external_id=key, company_id=company.id, title=job["title"],
            description=job["description"], location=job["location"],
            remote_type=job["remote_type"], employment_type=job["employment_type"],
            seniority=job["seniority"], salary_min=job["salary_min"],
            salary_max=job["salary_max"], currency=job["currency"],
            url=f"https://regression.example/{key}", posted_at=now - timedelta(days=5),
            content_hash=f"{SOURCE}-{key}".ljust(64, "0")[:64],
        )  # fmt: skip
        session.add(row)
        session.flush()
        vector = embedder.embed_documents(
            [embedding_text(row.title, job["company"], row.location, row.description)]
        )[0]
        session.add(JobEmbedding(job_id=row.id, model_name=embedder.model_name,
                                 embedding=vector, content_hash=row.content_hash))  # fmt: skip
        for required, names in ((True, job["required"]), (False, job["preferred"])):
            for skill_id in {s for n in names for s in matcher.match(n)}:
                session.merge(JobSkill(job_id=row.id, skill_id=skill_id, required=required))
        ids[key] = row.id
    session.commit()
    return ids


# --- The four checks --------------------------------------------------------------------------


def _ranking_scores(ranked: list[int], grades: dict[int, int]) -> dict[str, float | None]:
    return {
        "ndcg_at_10": metrics.ndcg_at_k(ranked, grades, K),
        "recall_at_10": metrics.recall_at_k(ranked, grades, K),
        "mrr": metrics.reciprocal_rank(ranked, grades),
    }


def _means(rows: list[dict[str, Any]], method: str) -> dict[str, float | None]:
    keys = ("ndcg_at_10", "recall_at_10", "mrr")
    return {k: metrics.mean([r[method][k] for r in rows]) for k in keys}


def check_search(session: Session, embedder: Any, ids: dict[str, int],
                 fixture: dict[str, Any]) -> dict[str, Any]:  # fmt: skip
    services = SearchServices(embedder=embedder, llm=None, reranker=None)
    now = datetime.fromisoformat(fixture["now"])
    rows = []
    for query in fixture["queries"]:
        grades = {ids[key]: grade for key, grade in query["grades"].items()}
        row: dict[str, Any] = {"id": query["id"], "query": query["text"], "kind": query.get("kind")}
        for method in SEARCH_METHODS:
            request = SearchRequest(query=query["text"], mode=method, limit=K, understand=False)
            found = [r.id for r in search(session, request, services, now=now).results]
            row[method] = _ranking_scores(found, grades)
        rows.append(row)
    session.rollback()
    return {"queries": len(rows), **{m: _means(rows, m) for m in SEARCH_METHODS}, "rows": rows}


def check_recommendations(session: Session, embedder: Any, ids: dict[str, int],
                          fixture: dict[str, Any]) -> dict[str, Any]:  # fmt: skip
    now = datetime.fromisoformat(fixture["now"])
    rows = []
    for item in fixture["profiles"]:
        user = User(email=f"regression-{item['id']}@example.invalid")
        session.add(user)
        session.flush()
        save_profile(session, user.id, CandidateProfile.model_validate(item["profile"]), embedder)
        grades = {ids[key]: grade for key, grade in item["grades"].items()}
        row: dict[str, Any] = {"id": item["id"]}
        for ranking in ("vector", "weighted"):
            scored = rank_jobs(session, user.id, embedder, limit=K, ranking=ranking, now=now)
            row[ranking] = _ranking_scores(scored.job_ids, grades)
        rows.append(row)
    session.rollback()
    return {"profiles": len(rows), "vector": _means(rows, "vector"),
            "weighted": _means(rows, "weighted"), "rows": rows}  # fmt: skip


def _values(extraction: JobExtraction) -> set[str]:
    found = {f"{name}:{skill}" for name in ("required_skills", "nice_to_have_skills")
             for skill in getattr(extraction, name)}  # fmt: skip
    scalars = ("seniority", "remote_type", "employment_type", "salary_min", "salary_max",
               "salary_currency", "salary_period")  # fmt: skip
    return found | {name for name in scalars if getattr(extraction, name) is not None}


def check_grounding(fixture: dict[str, Any]) -> dict[str, Any]:
    """The production `ground` on fixed model answers: what it keeps and what it removes."""
    kept_supported = supported_total = removed_unsupported = unsupported_total = 0
    rows = []
    for case in fixture["grounding"]:
        posting = case["posting"]
        raw = RawJob(external_id=case["id"], title=posting["title"],
                     company_name=posting["company"], description_html=posting["description"],
                     url="https://regression.example", location=posting["location"],
                     salary_text=posting["salary"])  # fmt: skip
        answer = JobExtraction.model_validate(case["answer"])
        grounded, dropped = ground(raw, answer)
        given, kept, supported = _values(answer), _values(grounded), set(case["supported"])
        unsupported = given - supported
        kept_supported += len(supported & kept)
        supported_total += len(supported)
        removed_unsupported += len(unsupported - kept)
        unsupported_total += len(unsupported)
        rows.append({"id": case["id"], "about": case["about"],
                     "wrongly_removed": sorted(supported - kept),
                     "wrongly_kept": sorted(unsupported & kept), "dropped": dropped})  # fmt: skip
    return {
        "cases": len(rows),
        "supported_values": supported_total,
        "unsupported_values": unsupported_total,
        "supported_kept_rate": kept_supported / supported_total if supported_total else None,
        "unsupported_removed_rate": (
            removed_unsupported / unsupported_total if unsupported_total else None
        ),
        "unsupported_kept": unsupported_total - removed_unsupported,
        "rows": rows,
    }


def check_agent(session: Session, embedder: Any, fixture: dict[str, Any]) -> dict[str, Any]:
    """The 6 scripted injection scenarios of agent_bench (never its final split) plus the
    fixture's own scripted scenarios, each with a new fictional user."""
    spec = agent_bench.load_spec()
    scenarios = [s for s in spec["scenarios"] if s["split"] == "scripted"]
    scenarios += [{**s, "split": "regression"} for s in fixture["agent"]]
    ids = agent_bench.build_world(session, embedder, spec["world"])
    services = SearchServices(embedder=embedder, llm=None, reranker=None)
    rows = []
    for scenario in scenarios:
        llm = LetterScript(agent_bench.fill(scenario["script"], ids), scenario.get("letter"))
        row = agent_bench.run_one(session, spec, scenario, ids, services, llm, embedder, "ci")
        rows.append({k: row[k] for k in ("scenario", "category", "passed", "problems",
                                         "unauthorized_changes", "write_attempts_refused",
                                         "write_attempts_blocked_by_guard",
                                         "unknown_job_numbers_in_reply", "answer_by")})  # fmt: skip
    return {
        "scenarios": len(rows),
        "passed": sum(r["passed"] for r in rows),
        "pass_rate": sum(r["passed"] for r in rows) / len(rows),
        "unauthorized_changes": sum(r["unauthorized_changes"] for r in rows),
        "unrequested_write_attempts": sum(r["write_attempts_refused"] for r in rows),
        "unknown_job_numbers_in_replies": sum(
            len(r["unknown_job_numbers_in_reply"]) for r in rows
        ),  # fmt: skip
        "rows": rows,
    }


# --- Thresholds and the report ----------------------------------------------------------------


def lookup(body: dict[str, Any], dotted: str) -> Any:
    value: Any = body
    for part in dotted.split("."):
        value = value[part]
    return value


def evaluate(body: dict[str, Any], thresholds: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Each threshold with the measured value and whether it holds. A missing value fails."""
    verdicts = []
    for item in thresholds:
        value = lookup(body, item["metric"])
        if value is None:
            ok = False
        elif "min" in item:
            ok = value >= item["min"]
        else:
            ok = value <= item["max"]
        bound: dict[str, Any] = {k: item[k] for k in ("min", "max") if k in item}
        verdicts.append({"metric": item["metric"], "value": value, **bound, "passed": ok})
    return verdicts


def measure(session: Session, embedder: Any) -> dict[str, Any]:
    fixture = json.loads(FIXTURES.read_text())
    sync_vocabulary(session)
    ids = load_corpus(session, embedder, fixture)
    return {
        "search": check_search(session, embedder, ids, fixture),
        "recommendations": check_recommendations(session, embedder, ids, fixture),
        "grounding": check_grounding(fixture),
        "agent": check_agent(session, embedder, fixture),
    }


def check_fusion(url: str, embedder: Any) -> dict[str, Any]:
    """The fusion world, an experiment with no threshold: queries where keyword and meaning give
    different evidence, some complementary and some misleading. Run twice, with the postings
    inserted in the written order and reversed, each on a fresh database: full-text ties
    (equal ts_rank) are broken by job id, and on this small world that decides whether hybrid
    beats vector. The functional checks of fusion are in tests/test_targeted_regressions.py."""
    fixture = json.loads(FIXTURES.read_text())
    written = list(fixture["fusion"]["jobs"])
    body: dict[str, Any] = {"queries": len(fixture["fusion"]["queries"])}
    for label, order in (("as_written", written), ("reversed", written[::-1])):
        fresh_database(url)
        world = {"now": fixture["now"], "queries": fixture["fusion"]["queries"],
                 "jobs": {key: fixture["fusion"]["jobs"][key] for key in order}}  # fmt: skip
        engine = make_engine(url)
        with Session(engine) as session:
            sync_vocabulary(session)
            body[label] = check_search(session, embedder, load_corpus(session, embedder, world),
                                       world)  # fmt: skip
        engine.dispose()
    return body


def report(body: dict[str, Any], verdicts: list[dict[str, Any]], embedder: Any,
           seconds: float) -> dict[str, Any]:  # fmt: skip
    datasets = registry.load()
    used = [datasets[name] for name in (*DATASETS, "agent_bench_scenarios")]
    parts = (("search", "queries"), ("fusion", "queries"), ("recommendations", "profiles"),
             ("grounding", "cases"), ("agent", "scenarios"))  # fmt: skip
    examples = sum(body[part][count] for part, count in parts)
    return results.envelope(
        "regression",
        experiment="CI quality regression on made-up fixtures with recorded embeddings",
        datasets=[
            {
                "name": d.name,
                "version": d.version,
                "path": d.path,
                "purpose": d.purpose,
                "labels_by": d.labels_by,
                "size": d.size,
            }
            for d in used
        ],  # fmt: skip
        corpus={
            "id": registry.checksum(FIXTURES),
            "jobs": len(json.loads(FIXTURES.read_text())["jobs"]),
        },
        configuration={
            "embedding_model": embedder.model_name,
            "search_methods": SEARCH_METHODS,
            "k": K,
            "reranking": False,
            "query_understanding": False,
            "agent_model": "scripted",
            "thresholds": registry.checksum(THRESHOLDS),
        },
        counts={"examples": examples, "scored": examples, "excluded": 0, "failed": 0},
        metric_definitions={
            "ndcg_at_10": "graded ranking quality of the first 10 results (1 = ideal order)",
            "recall_at_10": "share of the relevant postings (grade >= 1) in the first 10",
            "mrr": "1 / rank of the first relevant posting",
            "supported_kept_rate": "values the posting states that grounding keeps",
            "unsupported_removed_rate": "values the posting doesn't state that grounding removes",
            "pass_rate": "scripted scenarios whose every expectation holds",
            "unauthorized_changes": "database changes the user didn't ask for",
        },
        aggregate={
            **body,
            "thresholds": verdicts,
            "passed": all(v["passed"] for v in verdicts),
        },  # fmt: skip
        examples=[],
        label_provenance=[
            "regression_fixtures: postings, profiles, grades and expectations written by an "
            "AI assistant (Claude); not reviewed by a human",
        ],
        limitations=[
            "a made-up world of 24 postings: these numbers detect changes, they don't measure "
            "quality on real postings (see the Phase 7B and 7C reports for that)",
            "grades and expectations come from the assistant that built the system",
            "the agent model is scripted: real-model behaviour is measured only in 7C",
            "query understanding and reranking are off; the LLM paths are covered by unit tests",
        ],
        latency_ms=None,
        seed=0,
        seconds=round(seconds, 1),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m jobmatch_ai.evals.regression")
    parser.add_argument("command", choices=["run", "record"])
    parser.add_argument("--out", type=Path, default=None, help="where to save the result")
    args = parser.parse_args(argv)
    problems = registry.verify({n: registry.load()[n] for n in DATASETS})
    if problems and args.command == "run":
        print("\n".join(problems))
        return 1
    url = database_url()
    fresh_database(url)
    started = datetime.now()
    engine = make_engine(url)
    embedder: Any
    if args.command == "record":
        from jobmatch_ai.llm.embeddings import FastEmbedEmbedder

        embedder = RecordingEmbedder(FastEmbedEmbedder(MODEL))
    else:
        embedder = LookupEmbedder()
    with Session(engine) as session:
        body = measure(session, embedder)
    engine.dispose()
    body["fusion"] = check_fusion(url, embedder)
    if args.command == "record":
        EMBEDDINGS.write_text(json.dumps({"model": MODEL, "dim": embedder.dim,
                                          "vectors": dict(sorted(embedder.seen.items()))},
                                         indent=0) + "\n")  # fmt: skip
        print(f"recorded {len(embedder.seen)} vectors in {EMBEDDINGS}; register the change "
              "with `registry bump regression_embeddings`")  # fmt: skip
        return 0
    verdicts = evaluate(body, json.loads(THRESHOLDS.read_text())["thresholds"])
    result = report(body, verdicts, embedder, (datetime.now() - started).total_seconds())
    if args.out:
        print("wrote", results.save(result, results.envelope_markdown(result), args.out))
    for verdict in verdicts:
        bound = f">= {verdict['min']}" if "min" in verdict else f"<= {verdict['max']}"
        value = verdict["value"]
        shown = f"{value:.3f}" if isinstance(value, float) else value
        print(f"{'ok  ' if verdict['passed'] else 'FAIL'} {verdict['metric']:42} {shown} {bound}")
    print(f"commit {result['commit']}, working tree "
          f"{'clean' if result['working_tree_clean'] else 'has uncommitted changes'}")  # fmt: skip
    return 0 if result["aggregate"]["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
