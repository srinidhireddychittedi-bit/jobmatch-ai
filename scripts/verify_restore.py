"""Compares a restored database with the one it was backed up from (docs/backup-restore.md).

  uv run python scripts/verify_restore.py <original-url> <restored-url> [--report file.json]

Checks, table by table: row counts and a checksum of every row (md5 of the rows as text, in a
fixed order), the migration version, the pgvector extension, that every index exists and is
valid (pg_restore rebuilds them), sequence positions, and nearest-neighbour vector queries.
Exit code 0 only if everything matches.
"""

import argparse
import json
import sys
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Connection, text

from jobmatch_ai.db.session import make_engine

TABLES = """
SELECT table_name FROM information_schema.tables
WHERE table_schema = 'public' AND table_type = 'BASE TABLE' ORDER BY table_name
"""
INDEXES = """
SELECT c.relname AS index, t.relname AS table, i.indisvalid AS valid, am.amname AS method
FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid JOIN pg_class t ON t.oid = i.indrelid
JOIN pg_am am ON am.oid = c.relam JOIN pg_namespace n ON n.oid = t.relnamespace
WHERE n.nspname = 'public' ORDER BY c.relname
"""
SEQUENCES = "SELECT sequencename, last_value FROM pg_sequences WHERE schemaname = 'public'"


def snapshot(connection: Connection) -> dict[str, Any]:
    tables = {}
    for (name,) in connection.execute(text(TABLES)):
        # Every row as text, sorted, hashed: equal hashes mean equal contents.
        row = connection.execute(text(
            f'SELECT count(*), md5(coalesce(string_agg(t::text, E\'\\n\' ORDER BY t::text), \'\')) '
            f'FROM "{name}" t'
        )).one()  # fmt: skip
        tables[name] = {"rows": row[0], "md5": row[1]}
    return {
        "alembic_version": connection.execute(
            text("SELECT version_num FROM alembic_version")
        ).scalar_one(),
        "vector_extension": connection.execute(
            text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
        ).scalar_one_or_none(),
        "tables": tables,
        "indexes": [dict(r) for r in connection.execute(text(INDEXES)).mappings()],
        "sequences": {name: value for name, value in connection.execute(text(SEQUENCES))},
    }


def neighbours(connection: Connection, probes: list[str], exact: bool) -> list[list[int]]:
    """Ten nearest jobs to each probe vector. exact=False uses the HNSW index (approximate)."""
    connection.execute(text(f"SET enable_indexscan = {'off' if exact else 'on'}"))
    found = [
        [row[0] for row in connection.execute(text(
            "SELECT job_id FROM job_embeddings ORDER BY embedding <=> CAST(:v AS vector), job_id "
            "LIMIT 10"), {"v": probe})]
        for probe in probes
    ]  # fmt: skip
    connection.execute(text("RESET enable_indexscan"))
    return found


def compare(original_url: str, restored_url: str) -> dict[str, Any]:
    with make_engine(original_url).connect() as a, make_engine(restored_url).connect() as b:
        before, after = snapshot(a), snapshot(b)
        probes = [r[0] for r in a.execute(text(
            "SELECT embedding::text FROM job_embeddings ORDER BY job_id LIMIT 5"))]  # fmt: skip
        exact = (neighbours(a, probes, True), neighbours(b, probes, True))
        indexed = (neighbours(a, probes, False), neighbours(b, probes, False))
    differing = [name for name in before["tables"]
                 if before["tables"][name] != after["tables"].get(name)]  # fmt: skip
    checks = {
        "same_tables": sorted(before["tables"]) == sorted(after["tables"]),
        "same_rows_and_checksums": not differing,
        "same_migration_version": before["alembic_version"] == after["alembic_version"],
        "vector_extension_present": after["vector_extension"] is not None,
        "same_indexes": [i["index"] for i in before["indexes"]]
        == [i["index"] for i in after["indexes"]],
        "all_indexes_valid": all(i["valid"] for i in after["indexes"]),
        "hnsw_index_present": any(i["method"] == "hnsw" for i in after["indexes"]),
        "same_sequences": before["sequences"] == after["sequences"],
        # With no embeddings there is nothing to compare; `vector_probes` says how many.
        "same_exact_neighbours": exact[0] == exact[1],
    }
    return {
        "checked_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "ok": all(checks.values()),
        "checks": checks,
        # Informational: an HNSW index rebuilt by the restore may order near-ties differently.
        "same_hnsw_neighbours": indexed[0] == indexed[1],
        "vector_probes": len(probes),
        "differing_tables": differing,
        "alembic_version": after["alembic_version"],
        "vector_extension": after["vector_extension"],
        "rows": {name: t["rows"] for name, t in after["tables"].items()},
        "indexes": len(after["indexes"]),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("original_url")
    parser.add_argument("restored_url")
    parser.add_argument("--report", help="also write the result to this JSON file")
    args = parser.parse_args()
    result = compare(args.original_url, args.restored_url)
    output = json.dumps(result, indent=2)
    print(output)
    if args.report:
        with open(args.report, "w") as file:
            file.write(output + "\n")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
