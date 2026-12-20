# Phase 1: relational databases, hands on

Read this next to [schema.md](../schema.md), which explains every table, and
[models.py](../../src/jobmatch_ai/db/models.py), which defines them.

## The ideas

| Idea | Meaning | In this project |
|---|---|---|
| Table, row, column | A table holds one kind of thing. A row is one of them | `jobs`: one row per posting |
| Primary key | The column(s) that identify a row | `jobs.id` |
| Foreign key | A column that must point at an existing row elsewhere | `jobs.company_id` → `companies.id` |
| Many-to-many | Needs a link table, with one row per pair | `job_skills` joins `jobs` and `skills` |
| Constraint | A rule the database itself enforces | `salary_min <= salary_max` |
| Transaction | A group of changes that all happen or none do | One sync step, one test |
| Index | A sorted or otherwise searchable copy of some columns. Faster reads, slower writes | `ix_jobs_active_posted_at` |
| ORM | Python classes mapped to tables, so you work with objects | `class Job(Base)` |
| Session | The ORM's workspace: it tracks changed objects and sends them as SQL | `get_session()` gives each request its own |
| Migration | A versioned script that changes the schema | `db/migrations/versions/` |
| Vector column | A fixed-length list of numbers | `job_embeddings.embedding`, 384 numbers |

**Flush and commit are different.** `session.flush()` sends SQL but stays inside
the transaction. `session.commit()` makes it permanent. Until then,
`rollback()` undoes everything.

**A migration is not the same as a model.** Changing `models.py` changes only
Python. `alembic revision --autogenerate` compares the models with the database
and drafts a script, you review it, and `alembic upgrade head` runs it. It can't
see everything: the pgvector extension line had to be added by hand.

### Which index for which question

| Type | Good at | Example |
|---|---|---|
| B-tree (default) | `=`, `<`, `>`, sorting | Newest jobs |
| Partial | The same, for only the rows you query | Only `status = 'active'` |
| GIN | "Contains this item" | Words in `search_vector`, values in `aliases` |
| HNSW | Nearest vectors, approximately | Similar jobs |

HNSW is a graph: a search walks from point to point towards closer vectors. It
skips most rows, which makes it fast, and it can miss a true neighbour, which is
why it is called approximate.

## Practice

Start the database and open a SQL prompt:

```bash
docker compose up -d db --wait
uv run alembic upgrade head
docker compose exec db psql -U jobmatch -d jobmatch
```

`\dt` lists the tables, `\d jobs` describes one, and `\q` quits. Now paste the
blocks below in order. They run in one transaction that ends in `ROLLBACK`, so
they leave no rows behind.

**Insert a source, a company and a job.** `RETURNING` shows the new row, and the
sub-selects look up the foreign keys.

```sql
BEGIN;

INSERT INTO sources (name, base_url) VALUES ('practice', 'https://example.com');
INSERT INTO companies (name, normalized_name) VALUES ('Practice Ltd', 'practice');

INSERT INTO jobs (source_id, external_id, company_id, title, description, url, content_hash, posted_at)
VALUES (
    (SELECT id FROM sources WHERE name = 'practice'), 'p-1',
    (SELECT id FROM companies WHERE normalized_name = 'practice'),
    'Python Developer', 'Build APIs with PostgreSQL.', 'https://example.com/1', 'hash-1', now()
)
RETURNING id, title, status, created_at;
```

You never set `status` or `created_at`: the database filled in their defaults.

**Read it back with a join**, which follows the foreign key:

```sql
SELECT j.title, c.name AS company, s.name AS source
FROM jobs AS j
JOIN companies AS c ON c.id = j.company_id
JOIN sources AS s ON s.id = j.source_id
WHERE s.name = 'practice';
```

**Look at a generated column.** Postgres built this from the title and description:

```sql
SELECT search_vector FROM jobs WHERE external_id = 'p-1';
```

"Build" and "APIs" became the stems `build` and `api`. `A` marks title words and
`B` marks description words.

**Break a rule on purpose.** The savepoint lets you undo only the failed statement:

```sql
SAVEPOINT before_error;
UPDATE jobs SET salary_min = 90000, salary_max = 50000 WHERE external_id = 'p-1';
```

This fails with `ck_jobs_salary_range_valid`. Then:

```sql
ROLLBACK TO SAVEPOINT before_error;
```

**Run the upsert idea behind the sync.** The job already exists, so this updates it:

```sql
INSERT INTO jobs (source_id, external_id, title, description, url, content_hash)
SELECT source_id, external_id, 'Senior Python Developer', description, url, 'hash-2'
FROM jobs WHERE external_id = 'p-1'
ON CONFLICT (source_id, external_id)
DO UPDATE SET title = excluded.title, content_hash = excluded.content_hash
RETURNING id, title;
```

The id is unchanged. (The project's sync looks up existing rows first and then
inserts or updates through the ORM. The unique constraint is its safety net.)

**Compare vectors.** `<=>` is cosine distance, so similarity is `1 - distance`.
These have 3 numbers instead of 384:

```sql
SELECT 1 - ('[1,0,0]'::vector <=> '[0.9,0.1,0]'::vector) AS alike,
       1 - ('[1,0,0]'::vector <=> '[0,1,0]'::vector)     AS unrelated;
```

**See whether an index is used:**

```sql
EXPLAIN SELECT id FROM jobs WHERE status = 'active' ORDER BY posted_at DESC LIMIT 20;
```

On an empty table Postgres may choose `Seq Scan`: reading a tiny table whole is
cheaper than using an index.

**Undo everything:**

```sql
ROLLBACK;
SELECT count(*) FROM sources WHERE name = 'practice';
```

## Interview questions

1. Why is `job_skills` a table instead of a list column on `jobs`?
2. What is the difference between flush, commit and rollback?
3. Why does deleting a user cascade to their interactions, while deleting a source with jobs is refused?
4. Why can adding an index make a system slower?
5. What can Alembic's autogenerate miss?
