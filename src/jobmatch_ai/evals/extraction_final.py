"""Phase 7C: the confirmatory extraction evaluation on the 60 reserved postings.

Order matters and the code enforces it:
1. `freeze` records hashes of everything that decides an extraction (prompt, schema, grounding
   code, vocabulary, model, input limit) plus the metrics and acceptance criteria, and refuses
   to overwrite an existing protocol.
2. `sheet` writes the holdout postings for labelling, only once the protocol exists. The
   labels are written from the text alone, before any model answer exists.
3. `run` sends each posting once to the model, within a request budget, and saves every
   answer in a checkpoint as soon as it arrives. It refuses to run if anything frozen has
   changed, and it writes neither the extraction cache nor the jobs table, so holdout answers
   never reach production features.
4. The `extraction_final` suite in run.py scores the checkpoint against the labels.
"""

import argparse
import hashlib
import json
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from jobmatch_ai.config import get_settings
from jobmatch_ai.db.models import Company, Job, Source
from jobmatch_ai.evals import metrics
from jobmatch_ai.evals.extraction_eval import (
    FIELDS,
    Labels,
    canonical,
    compare_fields,
    language,
    ratio,
)
from jobmatch_ai.evals.live import RecordingLLM, redact
from jobmatch_ai.evals.results import git_commit, refuse_closed, working_tree_clean
from jobmatch_ai.ingest import extraction
from jobmatch_ai.ingest.extraction import JobExtraction, build_messages, ground
from jobmatch_ai.ingest.skills import SkillMatcher, skill_key, vocabulary_version
from jobmatch_ai.ingest.text import html_to_text, normalize_company_name
from jobmatch_ai.llm.base import LLMError, LLMUnavailableError
from jobmatch_ai.llm.pricing import estimate_cost_usd
from jobmatch_ai.llm.structured import (
    StructuredOutputError,
    generate_structured,
    strict_json_schema,
)

HOLDOUT = Path("evals/data/extraction_holdout.json")
LABELS = Path("evals/data/extraction_holdout_labels_ai.json")
PROTOCOL = Path("evals/protocols/extraction_final.json")
CHECKPOINT = Path("evals/results/extraction_final_answers.json")
SHEET = Path("evals/review/extraction_holdout_sheet.md")
SOURCE_FILES = ("ingest/extraction.py", "ingest/skills.py", "ingest/skills_vocabulary.json",
                "llm/structured.py", "llm/groq_client.py")  # fmt: skip
TOKENS_PER_MINUTE = 8000
ESTIMATED_TOKENS = 2700  # per posting, from the backfill (docs/ingestion.md)
STAGES = ("A: model answer", "B: after grounding", "C: after vocabulary")
# Scorer versions. v1 is what Phase 7C ran: it leaves out a whole posting whose label skips any
# field. v2 leaves out only the named fields, as the metric definition below says. A protocol
# names its scorer; one that names none (the Phase 7C protocol) is scored with v1.
POSTING_SKIP = "posting-skip-v1"
FIELD_SKIP = "field-skip-v2"

METRICS = {
    "validity": "answers that parsed against the schema (first try or after the one retry) "
                "over postings sent; provider errors are counted apart",
    "skills A/B": "exact match of skill names after lower-casing and punctuation removal, "
                  "answer versus label, with no vocabulary",
    "skills C": "vocabulary skills linked from the answer versus vocabulary skills linked "
                "from the label (what production stores); label skills outside the "
                "vocabulary are reported as vocabulary misses, not model misses",
    "precision / recall / f1": "micro-averaged over all postings; None when the denominator "
                               "is 0; required and preferred skills are also scored alone",
    "field accuracy": "right / judged (a field in the label's skip list is not judged)",
    "invented": "a value given although the label says the posting doesn't state one "
                "(unsupported attribute)",
    "wrong": "a value given where the posting states a different one (incorrect attribute)",
    "missed": "no value although the posting states one",
    "unknown handling": "postings whose label is null for a field and the answer is also null",
}  # fmt: skip

# Decided before any holdout answer exists. They describe the pipeline, they don't tune it.
ACCEPTANCE = {
    "validity_rate": {"min": 0.95},
    "skills_C_precision": {"min": 0.80},
    "skills_C_recall": {"min": 0.60},
    "seniority_accuracy": {"min": 0.75},
    "remote_type_accuracy": {"min": 0.80},
    "employment_type_accuracy": {"min": 0.80},
    "invented_rate_after_grounding": {"max": 0.05},
}


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]


def fingerprint() -> dict[str, Any]:
    """Everything that decides what the pipeline produces for a posting."""
    settings = get_settings()
    package = Path(extraction.__file__).parent.parent
    return {
        "prompt_version": extraction.PROMPT_VERSION,
        "system_prompt_sha": _sha(extraction.SYSTEM_PROMPT.encode()),
        "schema_sha": _sha(json.dumps(strict_json_schema(JobExtraction), sort_keys=True).encode()),
        "max_description_chars": extraction.MAX_DESCRIPTION_CHARS,
        "model": settings.extraction_model,
        "reasoning_effort": settings.llm_reasoning_effort,
        "vocabulary_version": vocabulary_version(),
        "source_sha": {name: _sha((package / name).read_bytes()) for name in SOURCE_FILES},
        "holdout_sha": _sha(HOLDOUT.read_bytes()),
    }


def freeze(path: Path = PROTOCOL) -> dict[str, Any]:
    if path.exists():
        raise SystemExit(f"{path} exists; a frozen protocol is never overwritten")
    protocol = {
        "frozen_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "commit": git_commit(),
        "working_tree_clean": working_tree_clean(),
        "fingerprint": fingerprint(),
        "stages": STAGES,
        "scorer": FIELD_SKIP,
        "metric_definitions": METRICS,
        "acceptance": ACCEPTANCE,
        "rules": [
            "each posting is sent once; only provider errors (no answer) are retried",
            "labels are written from the posting text before any model answer exists",
            "no prompt, rule, vocabulary or threshold change after seeing results; a bug fix "
            "produces a separate, labelled re-run and the first result is kept",
            "answers are not written to the extraction cache or the jobs table",
        ],
        "known_exposure": "29 of the 60 postings were graded for search from their titles in "
                          "Phase 4A; their extraction fields were never looked at",
    }  # fmt: skip
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(protocol, indent=1) + "\n")
    return protocol


def check_frozen(path: Path = PROTOCOL) -> dict[str, Any]:
    """Return the protocol; raise if it is missing or anything it froze has changed."""
    if not path.exists():
        raise SystemExit(f"no frozen protocol at {path}; run `freeze` first")
    protocol: dict[str, Any] = json.loads(path.read_text())
    changed = drift(protocol["fingerprint"], fingerprint())
    if changed:
        raise SystemExit(f"the frozen pipeline has changed: {changed}")
    return protocol


def drift(frozen: dict[str, Any], current: dict[str, Any]) -> list[str]:
    changed = [k for k in frozen if k != "source_sha" and frozen[k] != current.get(k)]
    sources = frozen.get("source_sha", {})
    changed += [k for k, v in sources.items() if current.get("source_sha", {}).get(k) != v]
    return changed


def scorer_of(protocol: dict[str, Any]) -> str:
    return str(protocol.get("scorer", POSTING_SKIP))


def left_out(label: Labels, scorer: str) -> bool:
    """Whether a labelled posting is left out of the score. Under v2 a skipped field is left
    out by compare_fields alone, and the rest of the posting is scored."""
    if scorer not in (POSTING_SKIP, FIELD_SKIP):
        raise ValueError(f"unknown scorer {scorer!r}")
    return scorer == POSTING_SKIP and bool(label.skip)


def holdout_keys() -> list[str]:
    return list(json.loads(HOLDOUT.read_text())["postings"])


def holdout_jobs(session: Session) -> dict[str, Job]:
    keys = set(holdout_keys())
    rows = session.execute(select(Job, Source.name).join(Source, Source.id == Job.source_id))
    found = {f"{source}:{job.external_id}": job for job, source in rows}
    return {key: found[key] for key in holdout_keys() if key in found and key in keys}


# --- Labelling sheet -----------------------------------------------------------------------


def sheet(session: Session) -> Path:
    """The posting text exactly as the model will see it, for writing labels blind."""
    check_frozen()
    from jobmatch_ai.ingest.enrich import payload_to_raw

    parts = ["# Holdout labelling sheet (never committed)\n"]
    for key, job in holdout_jobs(session).items():
        posting = extraction._posting(payload_to_raw(job.source_payload))
        parts.append(f"\n## {key}\n")
        parts += [f"**{name}:** {value}\n" for name, value in posting.items() if value]
    SHEET.parent.mkdir(parents=True, exist_ok=True)
    SHEET.write_text("\n".join(parts))
    return SHEET


# --- The run -------------------------------------------------------------------------------


def load_checkpoint(path: Path = CHECKPOINT) -> dict[str, Any]:
    if path.exists():
        data: dict[str, Any] = json.loads(path.read_text())
        return data
    return {"answers": {}, "sessions": []}


def write_checkpoint(data: dict[str, Any], path: Path = CHECKPOINT) -> None:
    refuse_closed(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=1) + "\n")
    temporary.replace(path)


def plan(pending: int, max_requests: int, requests_left: int | None, reserve: int) -> int:
    """How many postings this session may send: within its own budget and without taking the
    provider's remaining daily requests below the reserve. Each posting can need two requests
    (one schema retry), so the budget is halved conservatively."""
    allowed = max_requests // 2
    if requests_left is not None:
        allowed = min(allowed, max(0, (requests_left - reserve) // 2))
    return max(0, min(pending, allowed))


def run(session: Session, *, max_requests: int, reserve: int, llm: Any = None) -> dict[str, Any]:
    refuse_closed(CHECKPOINT)  # 7C's answers: even a run with nothing pending would add to them
    protocol = check_frozen()
    if not LABELS.exists():
        raise SystemExit(f"{LABELS} is missing: labels come before model answers")
    from jobmatch_ai.ingest.enrich import payload_to_raw

    data = load_checkpoint()
    llm = llm or RecordingLLM(timeout=60.0, max_retries=3)
    jobs = holdout_jobs(session)
    pending = [key for key in jobs if key not in data["answers"]]
    record: dict[str, Any] = {
        "started_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "commit": git_commit(),
        "working_tree_clean": working_tree_clean(),
        "labels_sha": _sha(LABELS.read_bytes()),
        "protocol_frozen_at": protocol["frozen_at"],
        "sent": 0,
        "stopped_because": None,
    }
    data["sessions"].append(record)
    budget = plan(len(pending), max_requests, None, reserve)
    for key in pending:
        if record["sent"] >= budget:
            record["stopped_because"] = "session budget reached"
            break
        left = getattr(llm, "requests_left", None)
        if left is not None and left - 2 < reserve:
            record["stopped_because"] = f"provider has {left} requests left (reserve {reserve})"
            break
        raw = payload_to_raw(jobs[key].source_payload)
        first = len(getattr(llm, "calls", []))
        started = time.perf_counter()
        entry: dict[str, Any] = {"at": datetime.now(UTC).isoformat(timespec="seconds"),
                                 "error": None, "answer": None}  # fmt: skip
        record["sent"] += 1
        try:
            result = generate_structured(llm, build_messages(raw), JobExtraction)
            entry.update(answer=result.value.model_dump(mode="json"), attempts=result.attempts,
                         model=result.model, input_tokens=result.usage.input_tokens,
                         output_tokens=result.usage.output_tokens,
                         cost_usd=estimate_cost_usd(result.model, result.usage))  # fmt: skip
        except StructuredOutputError as exc:
            entry.update(error=f"invalid output: {redact(str(exc))[:300]}", attempts=2,
                         input_tokens=exc.usage.input_tokens,
                         output_tokens=exc.usage.output_tokens)  # fmt: skip
        except LLMError as exc:
            entry["error"] = f"provider: {redact(f'{type(exc).__name__}: {exc}')[:300]}"
            record["stopped_because"] = "provider error"
            if isinstance(exc, LLMUnavailableError):
                write_checkpoint(data)
                break
            continue  # not saved as an answer: the posting stays pending
        entry["seconds"] = round(time.perf_counter() - started, 3)
        entry["calls"] = getattr(llm, "calls", [])[first:]
        data["answers"][key] = entry
        write_checkpoint(data)
        used = (entry.get("input_tokens") or 0) + (entry.get("output_tokens") or 0)
        if getattr(llm, "http", None) is not None:
            time.sleep(60 * used / TOKENS_PER_MINUTE)
    record["finished_at"] = datetime.now(UTC).isoformat(timespec="seconds")
    record["remaining"] = len([k for k in jobs if k not in data["answers"]])
    write_checkpoint(data)
    return record


# --- Scoring -------------------------------------------------------------------------------


def _names(values: list[str]) -> set[str]:
    return {skill_key(v) for v in values if skill_key(v)}


def _skill_counts(found: set[Any], expected: set[Any]) -> Counter[str]:
    return Counter(right=len(found & expected), extra=len(found - expected),
                   missed=len(expected - found))  # fmt: skip


def _prf(counts: Counter[str]) -> dict[str, Any]:
    right = counts["right"]
    precision = ratio(right, right + counts["extra"])
    recall = ratio(right, right + counts["missed"])
    return {"precision": precision, "recall": recall, "f1": metrics.f1(precision, recall),
            "right": right, "extra": counts["extra"], "missed": counts["missed"]}  # fmt: skip


def subgroup(raw_text: str, source: str) -> dict[str, str]:
    length = len(raw_text)
    return {
        "source": source,
        "language": language(raw_text),
        "length": "short (<3k)" if length < 3000 else "medium (3-6k)" if length <= 6000
        else "long (>6k)",
    }  # fmt: skip


def score_answers(session: Session, answers: dict[str, Any], labels: dict[str, Labels],
                  scorer: str = POSTING_SKIP) -> dict[str, Any]:  # fmt: skip
    from jobmatch_ai.ingest.enrich import payload_to_raw

    matcher = SkillMatcher(session)
    employers = {normalize_company_name(n) for n in session.scalars(select(Company.name))
                 if not matcher.match(n)}  # fmt: skip
    jobs = holdout_jobs(session)
    stage_skills: dict[str, dict[str, Counter[str]]] = {
        s: {part: Counter() for part in ("all", "required", "preferred")} for s in STAGES
    }
    stage_fields: dict[str, dict[str, Counter[str]]] = {
        s: {name: Counter() for name in FIELDS} for s in STAGES[:2]
    }
    unknown: Counter[str] = Counter()
    groups: dict[str, dict[str, Counter[str]]] = {}
    grounding = Counter[str]()
    errors = Counter[str]()
    examples: list[dict[str, Any]] = []
    vocabulary = Counter[str]()
    for key, entry in answers.items():
        want = labels.get(key)
        if want is None or left_out(want, scorer) or key not in jobs:
            errors["unlabelled_or_skipped"] += 1
            continue
        if entry["answer"] is None:
            errors["invalid_output"] += 1
            examples.append({"key": key, "error": entry["error"]})
            continue
        raw = payload_to_raw(jobs[key].source_payload)
        answer = JobExtraction.model_validate(entry["answer"])
        grounded, dropped = ground(raw, answer)
        source = key.split(":")[0]
        tags = subgroup(html_to_text(raw.description_html or ""), source)
        row: dict[str, Any] = {"key": key, **tags, "dropped": dropped}
        for stage, got in zip(STAGES[:2], (answer, grounded), strict=True):
            verdicts = compare_fields(got, want)
            for name, verdict in verdicts.items():
                stage_fields[stage][name][verdict] += 1
                if stage == STAGES[1] and getattr(want, name) is None:
                    unknown[f"{name}_{'kept_null' if verdict == 'right' else 'filled'}"] += 1
            for part, mine, theirs in (
                ("all", [*got.required_skills, *got.nice_to_have_skills],
                 [*want.required_skills, *want.nice_to_have_skills]),
                ("required", got.required_skills, want.required_skills),
                ("preferred", got.nice_to_have_skills, want.nice_to_have_skills),
            ):  # fmt: skip
                stage_skills[stage][part] += _skill_counts(_names(mine), _names(theirs))
            row[stage] = {n: v for n, v in verdicts.items() if v != "right"}
        before, after = compare_fields(answer, want), compare_fields(grounded, want)
        for name in after:
            change = (before[name], after[name])
            if change != (before[name], before[name]):
                grounding[f"{change[0]}->{change[1]}"] += 1
        for part, mine, theirs in (
            ("all", [*grounded.required_skills, *grounded.nice_to_have_skills],
             [*want.required_skills, *want.nice_to_have_skills]),
            ("required", grounded.required_skills, want.required_skills),
            ("preferred", grounded.nice_to_have_skills, want.nice_to_have_skills),
        ):  # fmt: skip
            stage_skills[STAGES[2]][part] += _skill_counts(
                canonical(matcher, mine), canonical(matcher, theirs)
            )
        label_skills = [*want.required_skills, *want.nice_to_have_skills]
        mentions = [*grounded.required_skills, *grounded.nice_to_have_skills]
        outside = [s for s in label_skills if not matcher.match(s)]
        vocabulary.update(label_skills=len(label_skills), label_outside_vocabulary=len(outside),
                          answer_mentions=len(mentions),
                          answer_unmatched=sum(not matcher.match(m) for m in mentions),
                          employer_named=sum(normalize_company_name(m) in employers
                                             for m in mentions))  # fmt: skip
        row["label_skills_outside_vocabulary"] = outside
        row["skills_extra_C"] = sorted(
            matcher.names[i]
            for i in canonical(matcher, mentions) - canonical(matcher, label_skills)
        )
        row["skills_missed_C"] = sorted(
            matcher.names[i]
            for i in canonical(matcher, label_skills) - canonical(matcher, mentions)
        )
        for group in tags.items():
            bucket = groups.setdefault(
                f"{group[0]}={group[1]}", {"skills": Counter(), "fields": Counter()}
            )
            bucket["skills"] += _skill_counts(
                canonical(matcher, mentions), canonical(matcher, label_skills)
            )
            bucket["fields"].update(after.values())
            bucket["fields"]["postings"] += 1
        row.update(seconds=entry.get("seconds"), attempts=entry.get("attempts"))
        examples.append(row)
        errors["scored"] += 1
    sent = len(answers)
    valid = sum(entry["answer"] is not None for entry in answers.values())
    aggregate: dict[str, Any] = {
        "validity": {"sent": sent, "valid": valid, "rate": ratio(valid, sent),
                     "first_try": sum(e.get("attempts") == 1 for e in answers.values()),
                     "after_retry": sum(e.get("attempts") == 2 and e["answer"] is not None
                                        for e in answers.values())},
        "skills": {s: {p: _prf(c) for p, c in parts.items()} for s, parts in stage_skills.items()},
        "fields": {s: {n: {**metrics.field_rates(c), **c} for n, c in parts.items()}
                   for s, parts in stage_fields.items()},
        "unknown_handling": dict(unknown),
        "grounding_changes": dict(grounding),
        "vocabulary": dict(vocabulary),
        "subgroups": {g: {"postings": b["fields"]["postings"], "skills_C": _prf(b["skills"]),
                          "field_accuracy": ratio(b["fields"]["right"],
                                                          sum(b["fields"][v] for v in
                                                              ("right", "wrong", "missed",
                                                               "invented")))}
                      for g, b in sorted(groups.items())},
        "errors": dict(errors),
    }  # fmt: skip
    aggregate["acceptance"] = acceptance(aggregate)
    return {"aggregate": aggregate, "examples": examples}


def acceptance(aggregate: dict[str, Any]) -> dict[str, Any]:
    after = aggregate["fields"].get(STAGES[1], {})
    invented = sum(f.get("invented", 0) for f in after.values())
    judged = sum(sum(f.get(v, 0) for v in ("right", "wrong", "missed", "invented"))
                 for f in after.values())  # fmt: skip
    values = {
        "validity_rate": aggregate["validity"]["rate"],
        "skills_C_precision": aggregate["skills"][STAGES[2]]["all"]["precision"],
        "skills_C_recall": aggregate["skills"][STAGES[2]]["all"]["recall"],
        "invented_rate_after_grounding": ratio(invented, judged),
        **{f"{n}_accuracy": after.get(n, {}).get("accuracy")
           for n in ("seniority", "remote_type", "employment_type")},
    }  # fmt: skip
    verdicts = {}
    for name, rule in ACCEPTANCE.items():
        value = values[name]
        passed = (
            None
            if value is None
            else (value >= rule["min"] if "min" in rule else value <= rule["max"])
        )
        verdicts[name] = {"value": value, **rule, "passed": passed}
    return verdicts


def usage_summary(answers: dict[str, Any]) -> dict[str, Any]:
    done = list(answers.values())
    seconds = [e["seconds"] for e in done if e.get("seconds") is not None]
    tokens = [(e.get("input_tokens") or 0) + (e.get("output_tokens") or 0) for e in done]
    requests = sum(len(e.get("calls", [])) for e in done)
    cost = sum(e.get("cost_usd") or 0 for e in done)
    valid = sum(e["answer"] is not None for e in done)
    return {
        "postings": len(done), "requests": requests,
        "input_tokens": sum(e.get("input_tokens") or 0 for e in done),
        "output_tokens": sum(e.get("output_tokens") or 0 for e in done),
        "tokens_per_posting": ratio(sum(tokens), len(done)),
        "estimated_cost_usd": round(cost, 6),
        "estimated_cost_per_valid_extraction": ratio(cost, valid),
        "latency_s": metrics.latency_summary(seconds) if seconds else None,
    }  # fmt: skip


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m jobmatch_ai.evals.extraction_final")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("freeze")
    sub.add_parser("check")
    sub.add_parser("sheet")
    sub.add_parser("status")
    go = sub.add_parser("run")
    go.add_argument("--max-requests", type=int, required=True)
    go.add_argument("--reserve", type=int, default=10, help="requests to leave for the day")
    args = parser.parse_args()
    if args.command == "freeze":
        print(json.dumps(freeze()["fingerprint"], indent=1))
        return
    if args.command == "check":
        print("frozen at", check_frozen()["frozen_at"], "- nothing has changed")
        return
    if args.command == "status":
        data = load_checkpoint()
        total = len(holdout_keys())
        print(
            f"{len(data['answers'])} of {total} answered; "
            f"{ESTIMATED_TOKENS * (total - len(data['answers']))} tokens estimated left"
        )
        return
    from jobmatch_ai.db.session import get_engine

    with Session(get_engine()) as session:
        if args.command == "sheet":
            print(sheet(session))
        else:
            print(json.dumps(run(session, max_requests=args.max_requests,
                                 reserve=args.reserve), indent=1))  # fmt: skip


if __name__ == "__main__":
    main()
