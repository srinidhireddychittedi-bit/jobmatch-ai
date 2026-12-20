"""Extraction pilot: a fixed, diverse sample of postings, extracted live and scored.

  uv run python -m jobmatch_ai.evals.extraction_eval sample            # choose the postings
  uv run python -m jobmatch_ai.evals.extraction_eval run [--limit 5]   # LIVE: uses API quota
  uv run python -m jobmatch_ai.evals.extraction_eval score             # compare with the labels
  uv run python -m jobmatch_ai.evals.extraction_eval review            # page for human review
  uv run python -m jobmatch_ai.evals.extraction_eval import FILE       # save human corrections

Three label files, never mixed. In evals/data/extraction_pilot_labels_*.json:
  ai                written by an AI assistant before the run
  automated_review  a second pass by the same assistant, with a quote for every value
  human             exists only after a person has reviewed postings and imported the result

`run` stores its results in the database like a normal extraction. Everything else is offline.
"""

import argparse
import hashlib
import json
import random
import re
import statistics
import time
from collections import Counter
from collections.abc import Callable
from importlib.resources import files
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from jobmatch_ai import grounding
from jobmatch_ai.db.models import Company, ExtractionCache, Job, JobSkill, Source
from jobmatch_ai.db.session import get_engine
from jobmatch_ai.evals import results
from jobmatch_ai.evals.live import RecordingLLM, redact
from jobmatch_ai.ingest.enrich import payload_to_raw
from jobmatch_ai.ingest.extraction import (
    PROMPT_VERSION,
    JobExtraction,
    build_messages,
    ground,
    input_hash,
)
from jobmatch_ai.ingest.skills import SkillMatcher, vocabulary_version
from jobmatch_ai.ingest.sync import extract_job
from jobmatch_ai.ingest.text import normalize_company_name, title_levels
from jobmatch_ai.llm.base import LLMError, LLMUnavailableError
from jobmatch_ai.llm.structured import StructuredOutputError

DATA = Path("evals/data")
SAMPLE_PATH = DATA / "extraction_pilot_sample.json"
AI_LABELS = DATA / "extraction_pilot_labels_ai.json"
AUTOMATED_LABELS = DATA / "extraction_pilot_labels_automated_review.json"
HUMAN_LABELS = DATA / "extraction_pilot_labels_human.json"
REVIEW_PAGE = Path("evals/review/extraction_review.html")
EARLIER_CHECK = DATA / "extraction_labels.json"

MAX_PILOT = 40
REVIEW_SIZE = 20
SEED = 20261220
FIELDS = (
    "seniority", "remote_type", "employment_type", "salary_min", "salary_max",
    "salary_currency", "salary_period",
)  # fmt: skip
TOKENS_PER_MINUTE = 8000  # free tier; `run` waits so that it stays below this
OLD_CUT = 6000  # the limit before extract-v2


class Labels(BaseModel):
    """What a posting states, according to one labeller."""

    model_config = ConfigDict(extra="forbid")

    seniority: str | None
    remote_type: str | None
    employment_type: str | None
    salary_min: int | None
    salary_max: int | None
    salary_currency: str | None
    salary_period: str | None
    required_skills: list[str]
    nice_to_have_skills: list[str]
    skip: list[str] = Field(default_factory=list)  # fields too ambiguous to score
    notes: str = ""


# --- Choosing the postings ------------------------------------------------------------

_LANGUAGE_WORDS = {
    "English": "and the with for we you is of to our in",
    "German": "und der die das mit für wir sie ist von zu den",
    "French": "et le la les des pour nous vous est une dans",
    "Dutch": "en het een van je voor wij met bij de jij",
}


def language(text: str) -> str:
    """The language whose common words occur most often. Rough, but fine for a sample."""
    counts = Counter(re.findall(r"\w+", text.lower()))
    return max(
        _LANGUAGE_WORDS, key=lambda name: sum(counts[w] for w in _LANGUAGE_WORDS[name].split())
    )


def states_pay(text: str) -> bool:
    return any(
        grounding.PAY_CUE.search(line) and any(a >= 1000 for a in grounding.amounts(line))
        for line in text.split("\n")
        if re.search(r"[€$£]|\b(?:EUR|USD|GBP|CHF)\b", line)
    )


Rule = Callable[[str, Job], bool]
BUCKETS: list[tuple[str, int, Rule]] = [
    (
        "salary stated only after 6,000 characters",
        5,
        lambda _, j: (
            states_pay(j.description[OLD_CUT:]) and not states_pay(j.description[:OLD_CUT])
        ),
    ),
    ("manager in the title", 4, lambda _, j: "manager" in j.title.lower()),
    ("title names several levels", 2, lambda _, j: len(title_levels(j.title)) > 1),
    (
        "product names with a vendor",
        2,
        lambda _, j: bool(re.search(r"HashiCorp|Azure \w+|AWS \w+", j.description)),
    ),
    ("German", 5, lambda _, j: language(j.description) == "German"),
    ("French or Dutch", 3, lambda _, j: language(j.description) in ("French", "Dutch")),
    ("intern or junior", 3, lambda _, j: title_levels(j.title) in ({"intern"}, {"junior"})),
    ("senior or higher", 3, lambda _, j: bool(title_levels(j.title) & {"senior", "lead"})),
    (
        "salary in the text only",
        3,
        lambda _, j: j.salary_min is None and states_pay(j.description[:OLD_CUT]),
    ),
    ("Remotive", 2, lambda source, _: source == "remotive"),
    ("Jobicy", 3, lambda source, _: source == "jobicy"),
]


def choose(session: Session) -> list[dict[str, Any]]:
    """Fill the buckets in order, at random with a fixed seed, at most one job per company."""
    rows = session.execute(
        select(Job, Source.name)
        .join(Source, Source.id == Job.source_id)
        .where(Job.status == "active", Job.duplicate_of_id.is_(None))
        .order_by(Job.id)
    ).all()
    jobs = {f"{source}:{job.external_id}": (source, job) for job, source in rows}
    earlier = [key for key in json.loads(EARLIER_CHECK.read_text())["jobs"] if key in jobs]
    chosen = [(key, "earlier five-posting check") for key in earlier]
    companies = {jobs[key][1].company_id for key in earlier}

    rng = random.Random(SEED)
    for name, count, rule in BUCKETS:
        fitting = [key for key, (source, job) in jobs.items() if rule(source, job)]
        rng.shuffle(fitting)
        for key in fitting:
            if count == 0:
                break
            if jobs[key][1].company_id not in companies:
                companies.add(jobs[key][1].company_id)
                chosen.append((key, name))
                count -= 1
    # Every second posting goes to review, so all the buckets are represented.
    sample = [
        {
            "key": key,
            "bucket": bucket,
            "language": language(jobs[key][1].description),
            "characters": len(jobs[key][1].description),
            "review": number % 2 == 0,
        }
        for number, (key, bucket) in enumerate(chosen[:MAX_PILOT])
    ]
    assert sum(bool(row["review"]) for row in sample) == REVIEW_SIZE
    return sample


def load_sample(session: Session) -> list[tuple[dict[str, Any], Job]]:
    jobs = {
        f"{source}:{job.external_id}": job
        for job, source in session.execute(
            select(Job, Source.name).join(Source, Source.id == Job.source_id)
        )
    }
    sample = json.loads(SAMPLE_PATH.read_text())["postings"]
    return [(row, jobs[row["key"]]) for row in sample if row["key"] in jobs]


# --- The live run ---------------------------------------------------------------------


def run(session: Session, limit: int) -> dict[str, Any]:
    llm = RecordingLLM(timeout=60.0, max_retries=5)
    matcher = SkillMatcher(session)
    postings: list[dict[str, Any]] = []
    for row, job in load_sample(session)[:limit]:
        first_call = len(llm.calls)
        entry: dict[str, Any] = {"key": row["key"], "bucket": row["bucket"], "error": None}
        postings.append(entry)
        try:
            outcome = extract_job(session, job, llm, matcher)
            session.commit()  # each paid-for result is kept, whatever happens next
        except (LLMError, StructuredOutputError) as exc:
            session.rollback()
            entry["error"] = redact(f"{type(exc).__name__}: {exc}")[:300]
            if isinstance(exc, LLMUnavailableError):
                break  # bad key, quota used up or outage: the next call would fail too
            continue
        entry["cache_hit"] = outcome.cache_hit
        entry["input_tokens"] = outcome.usage.input_tokens
        entry["output_tokens"] = outcome.usage.output_tokens
        entry["cost_usd"] = outcome.cost_usd
        entry["calls"] = llm.calls[first_call:]
        if not outcome.cache_hit:
            used = outcome.usage.input_tokens + outcome.usage.output_tokens
            time.sleep(60 * used / TOKENS_PER_MINUTE)
    unknown = dict(sorted(matcher.unknown.items(), key=lambda item: (-item[1], item[0])))
    calls = [call for entry in postings for call in entry.get("calls", [])]
    seconds = sorted(call["seconds"] for call in calls)
    done = [entry for entry in postings if entry["error"] is None]
    return {
        "model": llm.model,
        "prompt_version": PROMPT_VERSION,
        # Evidence that the labels existed, unchanged, when the model ran.
        "ai_labels_sha256": hashlib.sha256(AI_LABELS.read_bytes()).hexdigest(),
        "totals": {
            "postings": len(postings),
            "extracted": len(done),
            "from_cache": sum(entry["cache_hit"] for entry in done),
            "requests": len(llm.http),
            "rate_limited": sum(http["status"] == 429 for http in llm.http),
            "validation_retries": len(calls) - sum(not entry["cache_hit"] for entry in done),
            "input_tokens": sum(entry["input_tokens"] for entry in done),
            "output_tokens": sum(entry["output_tokens"] for entry in done),
            "cost_usd": round(sum(entry["cost_usd"] for entry in done), 6),
            "median_seconds": statistics.median(seconds) if seconds else None,
            "max_seconds": seconds[-1] if seconds else None,
        },
        "mentions_outside_the_vocabulary": unknown,
        "http": llm.http,
        "postings": postings,
    }


# --- Scoring --------------------------------------------------------------------------


def ratio(part: int, whole: int) -> float | None:
    return part / whole if whole else None


def f1(precision: float | None, recall: float | None) -> float | None:
    if precision is None or recall is None:
        return None
    return 2 * precision * recall / (precision + recall) if precision + recall else 0.0


def compare_fields(got: JobExtraction, want: Labels) -> dict[str, str]:
    """right | wrong | missed (stated, not found) | invented (not stated, filled in)."""
    verdicts = {}
    for name in FIELDS:
        if name in want.skip:
            continue
        have, expected = getattr(got, name), getattr(want, name)
        if isinstance(have, float):
            have = round(have)
        if have == expected:
            verdicts[name] = "right"
        elif have is None:
            verdicts[name] = "missed"
        else:
            verdicts[name] = "invented" if expected is None else "wrong"
    return verdicts


def canonical(matcher: SkillMatcher, names: list[str]) -> set[int]:
    return {skill_id for name in names for skill_id in matcher.match(name)}


def score(session: Session, labels: dict[str, Labels]) -> dict[str, Any]:
    """Score what is in the extraction cache: the model's own answer and the grounded one."""
    matcher = SkillMatcher(session)
    names = matcher.names
    employers = {
        normalize_company_name(name)
        for name in session.scalars(select(Company.name))
        if not matcher.match(name)  # "Grafana" or "Snowflake" can be a real skill
    }
    stages: dict[str, dict[str, Any]] = {
        stage: {"fields": {name: Counter() for name in FIELDS}, "skills": Counter()}
        for stage in ("model answer", "after grounding")
    }
    everything: Counter[str] = Counter()
    rows = []
    for row, job in load_sample(session):
        raw = payload_to_raw(job.source_payload)
        cached = session.get(ExtractionCache, (input_hash(build_messages(raw)), PROMPT_VERSION))
        if cached is None:
            continue
        answer = JobExtraction.model_validate(cached.result)
        grounded, dropped = ground(raw, answer)
        mentions = [*grounded.required_skills, *grounded.nice_to_have_skills]
        companies = [m for m in mentions if normalize_company_name(m) in employers]
        linked = set(session.scalars(select(JobSkill.skill_id).where(JobSkill.job_id == job.id)))
        extracted = canonical(matcher, mentions)
        everything.update(
            postings=1,
            skill_mentions=len(mentions),
            mentions_in_vocabulary=sum(bool(matcher.match(m)) for m in mentions),
            possible_company_names=len(companies),
            values_dropped=len(dropped),
            saved=job.extraction_hash == job.content_hash and extracted <= linked,
        )
        entry: dict[str, Any] = {
            "key": row["key"],
            "bucket": row["bucket"],
            "stored": {
                name: getattr(job, name)
                for name in ("seniority", "remote_type", "employment_type", "salary_min",
                             "salary_max", "currency")
            },
            "dropped": dropped,
            "possible_company_names": companies,  # check by hand: AWS Lambda or Lambda Inc.?
        }  # fmt: skip
        rows.append(entry)
        if (want := labels.get(row["key"])) is None:
            continue
        everything["labelled"] += 1
        for stage, got in (("model answer", answer), ("after grounding", grounded)):
            verdicts = compare_fields(got, want)
            for name, verdict in verdicts.items():
                stages[stage]["fields"][name][verdict] += 1
            found = canonical(matcher, [*got.required_skills, *got.nice_to_have_skills])
            expected = canonical(matcher, [*want.required_skills, *want.nice_to_have_skills])
            found_required = canonical(matcher, got.required_skills)
            expected_required = canonical(matcher, want.required_skills)
            stages[stage]["skills"].update(
                right=len(found & expected),
                extra=len(found - expected),
                missed=len(expected - found),
                required_right=len(found_required & expected_required),
                required_extra=len(found_required - expected_required),
                required_missed=len(expected_required - found_required),
            )
            if stage == "after grounding":
                entry["wrong_fields"] = {
                    name: {"verdict": verdict, "got": getattr(got, name),
                           "label": getattr(want, name)}
                    for name, verdict in verdicts.items()
                    if verdict != "right"
                }  # fmt: skip
                entry["skills_extra"] = sorted(names[i] for i in found - expected)
                entry["skills_missed"] = sorted(names[i] for i in expected - found)
    for part in stages.values():
        counts = part["skills"]
        for prefix in ("", "required_"):
            right = counts[f"{prefix}right"]
            part[f"{prefix}precision"] = ratio(right, right + counts[f"{prefix}extra"])
            part[f"{prefix}recall"] = ratio(right, right + counts[f"{prefix}missed"])
            part[f"{prefix}f1"] = f1(part[f"{prefix}precision"], part[f"{prefix}recall"])
    return {"counts": everything, "stages": stages, "postings": rows}


def label_differences(
    matcher: SkillMatcher, first: dict[str, Labels], second: dict[str, Labels]
) -> dict[str, Any]:
    """Where two labellers disagree about the same postings."""
    names = matcher.names
    compared: Counter[str] = Counter()
    agreed: Counter[str] = Counter()
    rows = []
    for key in first.keys() & second.keys():
        for name in FIELDS:
            if name in first[key].skip or name in second[key].skip:
                continue
            values = getattr(first[key], name), getattr(second[key], name)
            compared[name] += 1
            agreed[name] += values[0] == values[1]
            if values[0] != values[1]:
                rows.append({"key": key, "what": name, "first": values[0], "second": values[1]})
        for what in ("required_skills", "nice_to_have_skills"):
            one, two = (canonical(matcher, getattr(x[key], what)) for x in (first, second))
            if one != two:
                rows.append(
                    {
                        "key": key,
                        "what": what,
                        "first": ", ".join(sorted(names[i] for i in one - two)) or "-",
                        "second": ", ".join(sorted(names[i] for i in two - one)) or "-",
                    }
                )
    return {
        "agreement": {name: [agreed[name], compared[name]] for name in FIELDS},
        "differences": sorted(rows, key=lambda row: (row["key"], row["what"])),
    }


def load_labels(path: Path) -> dict[str, Labels]:
    labels = json.loads(path.read_text())["labels"]
    return {key: Labels.model_validate(value) for key, value in labels.items()}


WHO = {
    "ai": "written by an AI assistant before the run and **not reviewed by a human**",
    "automated_review": "from an automated review by the same AI assistant, with a quote for "
    "every value, and **not reviewed by a human**",
    "human": "reviewed by a human",
}


def unsupported_evidence(session: Session, path: Path) -> list[str]:
    """Values in a label file with evidence whose quote isn't in the posting."""
    content = json.loads(path.read_text())
    if "evidence" not in content:
        return []
    problems = []
    for row, job in load_sample(session):
        if (values := content["labels"].get(row["key"])) is None:
            continue
        posting = json.loads(
            build_messages(payload_to_raw(job.source_payload))[1]["content"].split("\n", 1)[1]
        )
        text = "\n".join(value or "" for value in posting.values())
        quotes = content["evidence"][row["key"]]
        for name in FIELDS:
            part = "salary" if name.startswith("salary") else name
            if values[name] is not None and not grounding.quote_in_text(quotes.get(part), text):
                problems.append(f"{row['key']} {name}")
    return problems


def _comparison_tables(report: dict[str, Any]) -> list[str]:
    these = f"{report['labels_by'].replace('_', ' ')} labels"
    comparison = report["comparison"]
    both = [
        stages["after grounding"] for stages in (comparison["with_ai_labels"], report["stages"])
    ]
    lines = ["", f"## The first AI labels and the {these}, same postings and same extraction", ""]
    rows = []
    for name in FIELDS:
        agreed, compared = comparison["agreement"][name]
        scores = [f"{c.get('right', 0)} of {sum(c.values())}" for c in
                  (part["fields"][name] for part in both)]  # fmt: skip
        rows.append([name, *scores, f"{agreed} of {compared}"])
    for name in (
        "precision",
        "recall",
        "f1",
        "required_precision",
        "required_recall",
        "required_f1",
    ):
        rows.append([f"skills: {name}", *[results.fmt(part[name]) for part in both], ""])
    lines += results.table(
        ["Extraction is right", "By the first AI labels", f"By the {these}", "The labels agree"],
        rows,
    )
    lines += [
        "",
        "Every difference between the two sets of labels. For skills: only in that set.",
        "",
    ]
    return lines + results.table(
        ["Posting", "What", "First AI labels", these.capitalize()],
        [
            [row["key"], row["what"], row["first"], row["second"]]
            for row in comparison["differences"]
        ],
    )


def to_markdown(report: dict[str, Any]) -> str:
    runs, counts = report["live_runs"], report["counts"]
    lines = [
        f"# Extraction pilot: {report['generated_at']}",
        "",
        f"Commit `{report['commit']}`, dataset `{report['dataset_version']}`, "
        f"model `{runs[0]['model']}`, prompt `{PROMPT_VERSION}`. Labels for "
        f"{counts['labelled']} of {counts['postings']} postings, {WHO[report['labels_by']]}.",
        "",
        "The sample was chosen to contain known problem cases, so these figures don't "
        "estimate the quality over all postings.",
        "",
        "## The live runs",
        "",
    ]
    lines += results.table(
        ["Measure", *[f"`{run['file']}`" for run in runs]],
        [[name, *[run["totals"][name] for run in runs]] for name in runs[0]["totals"]],
    )
    lines += ["", "## Checks on every posting", ""]
    lines += results.table(["Measure", "Value"], [[k, v] for k, v in counts.items()])
    for stage, part in report["stages"].items():
        lines += ["", f"## Compared with the labels: {stage}", ""]
        verdicts = ("right", "wrong", "missed", "invented")
        lines += results.table(
            ["Field", *verdicts],
            [[name, *[c.get(v, 0) for v in verdicts]] for name, c in part["fields"].items()],
        )
        skills = part["skills"]
        lines += [
            "",
            f"Vocabulary skills: precision {results.fmt(part['precision'])}, recall "
            f"{results.fmt(part['recall'])}, F1 {results.fmt(part['f1'])} "
            f"({skills['right']} right, {skills['extra']} extra, {skills['missed']} missed). "
            f"As *required* skills: precision {results.fmt(part['required_precision'])}, recall "
            f"{results.fmt(part['required_recall'])}, F1 {results.fmt(part['required_f1'])}.",
        ]
    if report["comparison"]:
        lines += _comparison_tables(report)
    lines += ["", "## Differences after grounding", ""]
    lines += results.table(
        ["Posting", "Fields", "Extra skills", "Missed skills"],
        [
            [
                row["key"],
                "; ".join(
                    f"{name} {d['verdict']}: {d['got']} (label {d['label']})"
                    for name, d in row["wrong_fields"].items()
                ),
                ", ".join(row["skills_extra"]),
                ", ".join(row["skills_missed"]),
            ]
            for row in report["postings"]
            if row.get("wrong_fields") or row.get("skills_extra") or row.get("skills_missed")
        ],
    )
    return "\n".join(lines) + "\n"


# --- Human review ---------------------------------------------------------------------


def review_page(session: Session) -> str:
    """One self-contained HTML file. It works offline and sends nothing anywhere."""
    postings = []
    for row, job in load_sample(session):
        if not row["review"]:
            continue
        raw = payload_to_raw(job.source_payload)
        messages = build_messages(raw)
        cached = session.get(ExtractionCache, (input_hash(messages), PROMPT_VERSION))
        if cached is None:
            continue
        answer = JobExtraction.model_validate(cached.result)
        grounded, dropped = ground(raw, answer)
        postings.append(
            {
                "key": row["key"],
                "title": job.title,
                "company": raw.company_name,
                "location": raw.location,
                "url": job.url,
                "text": json.loads(messages[1]["content"].split("\n", 1)[1])["description"],
                "extracted": {
                    name: round(value) if isinstance(value, float) else value
                    for name, value in grounded.model_dump().items()
                },
                "dropped": dropped,
            }
        )
    # "<" is escaped so that a posting can't close the script element.
    data = json.dumps({"postings": postings}, ensure_ascii=False).replace("<", "\\u003c")
    template = files("jobmatch_ai.evals").joinpath("review_template.html").read_text("utf-8")
    return template.replace("__DATA__", data)


def import_review(source: Path, known: set[str]) -> int:
    """Validate the downloaded file and merge it into the human label file."""
    reviewed = json.loads(source.read_text())["labels"]
    labels = {key: Labels.model_validate(value) for key, value in reviewed.items()}
    if unknown := labels.keys() - known:
        raise SystemExit(f"not in the pilot sample: {', '.join(sorted(unknown))}")
    merged = load_labels(HUMAN_LABELS) if HUMAN_LABELS.exists() else {}
    merged.update(labels)
    content = {
        "note": "Reviewed by a person with evals/review/extraction_review.html. The skill lists "
        "started from the model's answer, which can make a reviewer miss skills.",
        "labels_by": "human",
        "labels": {key: value.model_dump() for key, value in sorted(merged.items())},
    }
    HUMAN_LABELS.write_text(json.dumps(content, indent=1, ensure_ascii=False) + "\n")
    return len(labels)


# --- Commands -------------------------------------------------------------------------


def save_score(session: Session, labels_path: Path) -> Path:
    runs = [
        {"file": path.name, **json.loads(path.read_text())}
        for path in sorted(results.RESULTS_DIR.glob("extraction_run_*.json"))
    ]
    runs = [run for run in runs if run["prompt_version"] == PROMPT_VERSION]
    if not runs:
        raise SystemExit("run the extraction first")
    labels = load_labels(labels_path)
    if unsupported := unsupported_evidence(session, labels_path):
        raise SystemExit("not supported by the posting: " + "; ".join(unsupported))
    scores = score(session, labels)
    comparison = None
    if labels_path != AI_LABELS:
        ai = {key: value for key, value in load_labels(AI_LABELS).items() if key in labels}
        comparison = {
            "with_ai_labels": score(session, ai)["stages"],
            **label_differences(SkillMatcher(session), ai, labels),
        }
    labels_by = json.loads(labels_path.read_text())["labels_by"]
    report = results.stamp(
        "extraction_pilot" if labels_by == "ai" else f"extraction_pilot_{labels_by}",
        vocabulary_version=vocabulary_version(),
        dataset_version=results.dataset_version(session),
        labels_file=str(labels_path),
        labels_by=labels_by,
        live_runs=[{k: run[k] for k in ("file", "model", "totals")} for run in runs],
        comparison=comparison,
        **scores,
    )
    return results.save(report, to_markdown(report))


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m jobmatch_ai.evals.extraction_eval")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("sample", help="choose the postings")
    live = commands.add_parser("run", help="extract them with the real LLM (uses quota)")
    live.add_argument("--limit", type=int, default=MAX_PILOT)
    commands.add_parser("score", help="compare with every label file that exists")
    commands.add_parser("review", help="write the review page")
    importer = commands.add_parser("import", help="save the downloaded review")
    importer.add_argument("file", type=Path)
    args = parser.parse_args()

    with Session(get_engine()) as session:
        if args.command == "sample":
            if SAMPLE_PATH.exists():
                raise SystemExit(f"{SAMPLE_PATH} exists; labels depend on it, so it stays fixed")
            content = {
                "seed": SEED,
                "dataset_version": results.dataset_version(session),
                "postings": choose(session),
            }
            SAMPLE_PATH.write_text(json.dumps(content, indent=1) + "\n")
            print(f"wrote {SAMPLE_PATH}")
        elif args.command == "run":
            report = results.stamp(
                "extraction_run",
                dataset_version=results.dataset_version(session),
                **run(session, min(args.limit, MAX_PILOT)),
            )
            lines = [f"# Live extraction run: {report['generated_at']}", ""]
            lines += [f"Commit `{report['commit']}`, dataset `{report['dataset_version']}`.", ""]
            lines += results.table(["Measure", "Value"], list(report["totals"].items()))
            print("wrote", results.save(report, "\n".join(lines) + "\n"))
            print(json.dumps(report["totals"], indent=1))
        elif args.command == "score":
            for path in (AI_LABELS, AUTOMATED_LABELS, HUMAN_LABELS):
                if path.exists():
                    print("wrote", save_score(session, path))
        elif args.command == "review":
            REVIEW_PAGE.parent.mkdir(parents=True, exist_ok=True)
            REVIEW_PAGE.write_text(review_page(session), encoding="utf-8")
            print(f"open {REVIEW_PAGE} in a browser")
        else:
            known = {row["key"] for row, _ in load_sample(session)}
            print(f"saved {import_review(args.file, known)} reviewed postings to {HUMAN_LABELS}")


if __name__ == "__main__":
    main()
