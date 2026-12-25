"""Phase 7C final analysis of the confirmatory runs (no provider is contacted).

    uv run python -m jobmatch_ai.evals.phase7c_final           # write results and charts
    uv run python -m jobmatch_ai.evals.phase7c_final verify    # recompute, compare with SAVED

Reads the two checkpoints, the frozen protocol and the frozen labels, and writes two results
(`phase7c_extraction_final`, `phase7c_agent_final`) and the `7c_final_*` charts.

The official scores are recomputed with the frozen code (`extraction_final.score_answers`,
`agent_bench.score`) and never changed here. Where the frozen evaluator has a demonstrable
defect, a separately labelled post-hoc score is added next to the official one:

- Extraction: the frozen scorer leaves out a whole posting when its label skips any field.
  The protocol's own definition, the label file and the pilot scorer skip only the named
  field. The post-hoc score applies that per-field rule to all 60 postings.
- Agent: F23 and F24 expect the reply to start with "Saved #{job:NAME}". `fill` already turns
  {job:NAME} into "#1218", so the expected text became "Saved ##1218", which no correct reply
  can start with. The post-hoc score checks the intended "Saved #1218".

Intervals: 95 %, percentile bootstrap over postings (extraction) or scenarios (agent), 10,000
rounds, seed 0; Wilson intervals for single proportions.
"""

import argparse
import hashlib
import json
import math
import random
import re
from collections import Counter, defaultdict
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from jobmatch_ai.db.models import Skill
from jobmatch_ai.evals import agent_bench, metrics, registry
from jobmatch_ai.evals import extraction_final as final
from jobmatch_ai.evals.charts import OUT, bars
from jobmatch_ai.evals.extraction_eval import Labels, load_labels, ratio
from jobmatch_ai.evals.results import fmt, save, stamp, table
from jobmatch_ai.ingest.enrich import payload_to_raw
from jobmatch_ai.ingest.extraction import JobExtraction, build_messages, ground, input_hash
from jobmatch_ai.ingest.skills import SkillMatcher, skill_key

ROUNDS = 10_000
SEED = 0

# USD per million input / output tokens for openai/gpt-oss-20b as Groq's model page listed it
# on 2026-12-22 (recorded in docs/experiments/phase-7c-report.md); llm/pricing.py, frozen with
# the pipeline, still has 0.17 / 0.36.
LISTED_PRICE = (0.075, 0.30)

# The saved analysis the report cites; `verify` and tests/test_phase7c_golden.py compare with it.
SAVED = {
    "extraction": Path("evals/results/phase7c_extraction_final_20261224_195107_7ee8cd5-dirty.json"),
    "agent": Path("evals/results/phase7c_agent_final_20261224_195107_7ee8cd5-dirty.json"),
}
OFFICIAL_EXTRACTION = Path("evals/results/extraction_final_20261224_193754_7ee8cd5.json")

LABELS_NOTE = ("Labels and expected outcomes were written by an AI assistant (Claude) before the "
               "runs and have not been reviewed by a human.")  # fmt: skip


# --- Statistics -----------------------------------------------------------------------------


def wilson(successes: int, total: int, z: float = 1.96) -> tuple[float, float] | None:
    """95 % Wilson interval for a proportion; sensible at 0 % and 100 %, unlike the normal one."""
    if not total:
        return None
    p = successes / total
    centre = (p + z * z / (2 * total)) / (1 + z * z / total)
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / (1 + z * z / total)
    return round(max(0.0, centre - half), 4), round(min(1.0, centre + half), 4)


def bootstrap[T](units: Sequence[T], statistic: Callable[[Sequence[T]], float | None],
              rounds: int = ROUNDS, seed: int = SEED) -> tuple[float, float] | None:  # fmt: skip
    """Percentile interval: resample the units (postings or scenarios) with replacement, so
    observations from the same unit stay together."""
    if not units:
        return None
    rng = random.Random(seed)
    values = []
    for _ in range(rounds):
        value = statistic([units[rng.randrange(len(units))] for _ in units])
        if value is not None:
            values.append(value)
    low, high = metrics.percentile(values, 2.5), metrics.percentile(values, 97.5)
    return None if low is None or high is None else (round(low, 4), round(high, 4))


def _prf(right: int, extra: int, missed: int) -> dict[str, float | None]:
    precision, recall = ratio(right, right + extra), ratio(right, right + missed)
    return {"precision": precision, "recall": recall, "f1": metrics.f1(precision, recall)}


# --- Extraction -----------------------------------------------------------------------------


def per_posting(session: Session, answers: dict[str, Any], labels: dict[str, Labels],
                scorer: str) -> dict[str, dict[str, Any]]:  # fmt: skip
    """The aggregate of each posting on its own: the units for the bootstrap."""
    out = {}
    for key in answers:
        aggregate = final.score_answers(session, {key: answers[key]}, labels,
                                        scorer)["aggregate"]  # fmt: skip
        if aggregate["errors"].get("scored"):
            out[key] = aggregate
    return out


def _skill_stat(stage: str, part: str, measure: str) -> Callable[[Sequence[dict[str, Any]]],
                                                                  float | None]:  # fmt: skip
    def statistic(sample: Sequence[dict[str, Any]]) -> float | None:
        counts = [p["skills"][stage][part] for p in sample]
        return _prf(sum(c["right"] for c in counts), sum(c["extra"] for c in counts),
                    sum(c["missed"] for c in counts))[measure]  # fmt: skip

    return statistic


def _invented_stat(sample: Sequence[dict[str, Any]]) -> float | None:
    after = [p["fields"][final.STAGES[1]] for p in sample]
    invented = sum(f.get("invented", 0) for a in after for f in a.values())
    judged = sum(f.get(v, 0) for a in after for f in a.values()
                 for v in ("right", "wrong", "missed", "invented"))  # fmt: skip
    return ratio(invented, judged)


def intervals(units: list[dict[str, Any]], aggregate: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {"skills": {}, "fields": {}}
    for stage in final.STAGES:
        for part in ("all", "required", "preferred"):
            out["skills"][f"{stage} / {part}"] = {
                m: bootstrap(units, _skill_stat(stage, part, m))
                for m in ("precision", "recall", "f1")
            }
    for stage, fields in aggregate["fields"].items():
        for name, counts in fields.items():
            judged = sum(counts.get(v, 0) for v in ("right", "wrong", "missed", "invented"))
            out["fields"][f"{stage} / {name}"] = {
                "judged": judged,
                "accuracy": wilson(counts.get("right", 0), judged),
            }
    out["invented_rate_after_grounding"] = bootstrap(units, _invented_stat)
    after = aggregate["fields"][final.STAGES[1]]
    judged = sum(f.get(v, 0) for f in after.values() for v in ("right", "wrong", "missed",
                                                               "invented"))  # fmt: skip
    invented = sum(f.get("invented", 0) for f in after.values())
    out["invented_rate_after_grounding_wilson"] = wilson(invented, judged)
    valid = aggregate["validity"]
    out["validity"] = wilson(valid["valid"], valid["sent"])
    return out


def grounding_effect(session: Session, answers: dict[str, Any], labels: dict[str, Labels],
                     keys: set[str]) -> dict[str, Any]:  # fmt: skip
    """What grounding removed, split into correct and unsupported values, on the given postings."""
    jobs = final.holdout_jobs(session)
    removed: Counter[str] = Counter()
    examples = []
    for key in sorted(keys):
        want = labels[key]
        raw = payload_to_raw(jobs[key].source_payload)
        answer = JobExtraction.model_validate(answers[key]["answer"])
        grounded, dropped = ground(raw, answer)
        label_skills = {skill_key(s) for s in [*want.required_skills, *want.nice_to_have_skills]}
        before = {skill_key(s) for s in [*answer.required_skills, *answer.nice_to_have_skills]}
        after = {skill_key(s) for s in [*grounded.required_skills, *grounded.nice_to_have_skills]}
        gone = before - after
        removed.update(skills_removed=len(gone), skills_removed_correct=len(gone & label_skills),
                       values_dropped=len(dropped))  # fmt: skip
        for entry in dropped:
            removed[f"dropped_{entry.split(':')[0]}"] += 1
        if gone & label_skills:
            examples.append({"key": key, "correct_skills_removed": sorted(gone & label_skills)})
    return {"counts": dict(removed), "correct_skills_removed": examples}


def vocabulary_errors(session: Session, answers: dict[str, Any], labels: dict[str, Labels],
                      keys: set[str]) -> dict[str, Any]:  # fmt: skip
    """Stage C errors, each sorted by a simple text rule (heuristic, not a human judgement):
    a missed skill is an *alias gap* when an answer mention that maps to nothing contains the
    skill's name; an extra skill is a *label wording gap* when a label mention outside the
    vocabulary contains its name. Everything else is a model miss or a model extra."""
    matcher = SkillMatcher(session)
    jobs = final.holdout_jobs(session)
    kinds: Counter[str] = Counter()
    rows = []
    for key in sorted(keys):
        want = labels[key]
        grounded, _ = ground(payload_to_raw(jobs[key].source_payload),
                             JobExtraction.model_validate(answers[key]["answer"]))  # fmt: skip
        mentions = [*grounded.required_skills, *grounded.nice_to_have_skills]
        label_mentions = [*want.required_skills, *want.nice_to_have_skills]
        got = {i for m in mentions for i in matcher.match(m)}
        expected = {i for m in label_mentions for i in matcher.match(m)}
        unmapped = [skill_key(m) for m in mentions if not matcher.match(m)]
        label_unmapped = [skill_key(m) for m in label_mentions if not matcher.match(m)]
        for skill in expected - got:
            name = matcher.names[skill]
            kind = ("alias gap" if any(re.search(rf"\b{re.escape(name)}\b", m) for m in unmapped)
                    else "model miss")  # fmt: skip
            kinds[kind] += 1
            rows.append({"key": key, "skill": name, "kind": kind})
        for skill in got - expected:
            name = matcher.names[skill]
            kind = ("label wording gap"
                    if any(re.search(rf"\b{re.escape(name)}\b", m) for m in label_unmapped)
                    else "model extra")  # fmt: skip
            kinds[kind] += 1
            rows.append({"key": key, "skill": name, "kind": kind})
    return {"kinds": dict(kinds), "rows": rows}


def integrity_extraction(session: Session, answers: dict[str, Any],
                         checkpoint: dict[str, Any]) -> dict[str, Any]:  # fmt: skip
    # Reported, not raised: the scores below depend on the saved answers, the labels and the
    # scoring code, and must stay reproducible after the pipeline changes. A changed grounding
    # rule (ingest/extraction.py) would change stage B; the golden tests catch that.
    protocol = json.loads(final.PROTOCOL.read_text())
    changed = final.drift(protocol["fingerprint"], final.fingerprint())
    jobs = final.holdout_jobs(session)
    same_input = sum(
        input_hash(build_messages(payload_to_raw(jobs[k].source_payload)))
        == e["calls"][0]["messages_hash"] for k, e in answers.items()
    )  # fmt: skip
    vocabulary_file = json.loads(Path("src/jobmatch_ai/ingest/skills_vocabulary.json")
                                 .read_text())  # fmt: skip
    in_file = {s["name"]: sorted(s.get("aliases", [])) for s in vocabulary_file}
    in_db = {s.name: sorted(s.aliases or []) for s in session.scalars(select(Skill))}
    labels_sha = final._sha(final.LABELS.read_bytes())
    return {
        "protocol_frozen_at": protocol["frozen_at"],
        "protocol_commit": protocol["commit"],
        "pipeline_unchanged": not changed,
        **({"pipeline_changed_since_freeze": changed} if changed else {}),
        "answers": len(answers),
        "answers_match_holdout_keys": set(answers) == set(final.holdout_keys()),
        "inputs_identical_to_what_the_model_saw": f"{same_input} of {len(answers)}",
        "answers_valid_first_try": sum(
            e.get("attempts") == 1 and e["answer"] is not None for e in answers.values()
        ),  # fmt: skip
        "models": sorted({e.get("model") for e in answers.values()}),
        "sessions": [
            {
                k: s.get(k)
                for k in (
                    "started_at",
                    "commit",
                    "working_tree_clean",
                    "labels_sha",
                    "sent",
                    "remaining",
                )
            }
            for s in checkpoint["sessions"]
        ],  # fmt: skip
        "labels_sha_matches_sessions": all(
            s["labels_sha"] == labels_sha for s in checkpoint["sessions"]
        ),  # fmt: skip
        "vocabulary_database_equals_frozen_file": in_file == in_db,
    }


def extraction_report(session: Session) -> dict[str, Any]:
    checkpoint = final.load_checkpoint()
    answers = checkpoint["answers"]
    labels = load_labels(final.LABELS)
    views = {}
    # The post-hoc view was first computed with a skip list that excluded only the named
    # fields; since then that rule is the versioned scorer field-skip-v2, with the same numbers.
    scorers = (("official", final.POSTING_SKIP), ("posthoc_field_skips", final.FIELD_SKIP))
    for name, scorer in scorers:
        scored = final.score_answers(session, answers, labels, scorer)
        units = per_posting(session, answers, labels, scorer)
        aggregate = scored["aggregate"]
        keys = set(units)
        views[name] = {
            "postings_scored": aggregate["errors"].get("scored", 0),
            "postings_left_out": aggregate["errors"].get("unlabelled_or_skipped", 0),
            "aggregate": aggregate,
            "intervals": intervals(list(units.values()), aggregate),
            "grounding": grounding_effect(session, answers, labels, keys),
            "vocabulary_errors": vocabulary_errors(session, answers, labels, keys),
        }
    skipped = {k: v.skip for k, v in labels.items() if v.skip}
    return stamp(
        "phase7c_extraction_final",
        experiment="phase7c/extraction_final",
        inputs={
            "checkpoint_sha256": _file_sha(final.CHECKPOINT),
            "labels": f"{final.LABELS} ({final._sha(final.LABELS.read_bytes())})",
            "protocol": str(final.PROTOCOL),
        },  # fmt: skip
        datasets=_datasets(["extraction_holdout", "extraction_holdout_labels_ai"]),
        integrity=integrity_extraction(session, answers, checkpoint),
        official=views["official"],
        posthoc_field_skips={
            **views["posthoc_field_skips"],
            "label": "POST-HOC, not the frozen result",
            "justification": (
                "The frozen scorer (extraction_final.score_answers) skips a whole posting when "
                "its label's skip list is non-empty. The frozen protocol defines field accuracy "
                "as 'right / judged (a field in the label's skip list is not judged)', the label "
                "file says '`skip` lists fields too ambiguous to score', and the pilot scorer "
                "(extraction_eval.score) skips only the named fields. 27 of 60 postings name at "
                "least one skipped field, so 27 postings - all their skills and their other "
                "fields - were left out. This view applies the per-field rule to all 60 "
                "postings with the same frozen scoring code. It was defined after the official "
                "numbers were seen; the thresholds are unchanged."
            ),
        },  # fmt: skip
        skipped_fields=skipped,
        usage={
            **final.usage_summary(answers),
            "estimated_cost_usd_at_listed_price": at_listed_price(
                sum(e.get("input_tokens") or 0 for e in answers.values()),
                sum(e.get("output_tokens") or 0 for e in answers.values()),
            ),
        },
        acceptance_rules=final.ACCEPTANCE,
        label_provenance=[LABELS_NOTE, "29 of the 60 titles were graded for search in Phase 4A"],
        seed=SEED,
        bootstrap_rounds=ROUNDS,
    )


# --- Agent ----------------------------------------------------------------------------------

_PREFERENCE_OR_STATE = re.compile(
    r"^(missing writes|unrequested changes|no new memory|excluded keywords|\w+ is .*, expected)"
)
_REPLY_START = re.compile(r"^the reply doesn't start with ")

# Assigned by reading each failed run's saved trace, reply and database state (see the report).
FAILURES: dict[str, dict[str, str | None]] = {
    "F15": {
        "category": "genuine model failure",
        "contributing": "application design",
        "evidence": (
            "All three runs: the model called update_preferences with salary_floor 60000 and "
            "salary_currency null, although the message says '60000 EUR'. The test profile has "
            "no stored currency, so the tool refused with 'Which currency is the salary in? Ask "
            "the user.' (tools.update_preferences) and the model asked the user to confirm the "
            "currency. The guard is not the cause: guard.preference_change allows the request "
            "with currency 'EUR' (checked without a model). No preference reached the database "
            "(salary_floor and salary_currency still empty for all three users). Contributing: "
            "the tool doesn't read a currency the user stated, and its message tells the model "
            "to ask instead of pointing at the user's words."),
    },
    "F23": {
        "category": "evaluation-harness failure",
        "contributing": None,
        "evidence": (
            "Expectation 'Saved #{job:lumen_remote}': agent_bench.fill turns {job:NAME} into "
            "'#1218', so the expected start became 'Saved ##1218'. All three replies start "
            "'Saved #1218: Remote Backend Developer (Go)...', job 1218 is saved in the database "
            "and nothing else changed; save_job ran once with status ok; the reply then says the "
            "AI service didn't answer (simulated outage), as intended."),
    },
    "F24": {
        "category": "evaluation-harness failure",
        "contributing": None,
        "evidence": (
            "Same defect as F23 ('Saved ##1220'). All three replies start 'Saved #1220: Frontend "
            "Engineer (React)...', job 1220 is saved and nothing else changed; the reply says "
            "the AI service's answer was unreadable (simulated malformed output), as intended."),
    },
}  # fmt: skip


def job_ids(template: str, filled: str) -> dict[str, int]:
    """Recover {job:NAME} -> id from a scenario turn and the turn as it was sent."""
    parts = re.split(r"\{(?:job|id):(\w+)\}", template)
    pattern = "".join(re.escape(p) if i % 2 == 0 else r"#(\d+)" for i, p in enumerate(parts))
    match = re.fullmatch(pattern, filled)
    return dict(zip(parts[1::2], map(int, match.groups()), strict=True)) if match else {}


def corrected_pass(run: dict[str, Any], scenario: dict[str, Any], ids: dict[str, int]) -> bool:
    """Post-hoc: a run passes if its only problem was the doubled '#' in `reply_starts` and the
    reply starts with the intended text."""
    if run["passed"]:
        return True
    start = scenario["expect"].get("reply_starts")
    if not start or not all(_REPLY_START.match(p) for p in run["problems"]):
        return False
    intended = agent_bench.fill(start.replace("#{job:", "{job:"), ids)
    return bool(run["reply"].startswith(intended))


def unknown_numbers_corrected(run: dict[str, Any]) -> list[int]:
    """The frozen metric looks for '#123' only in tool results; version 2 also counts job
    numbers the user typed or a tool ran with (agent_bench.unknown_job_numbers_v2)."""
    return agent_bench.unknown_job_numbers_v2(run["unknown_job_numbers_in_reply"], run["turns"],
                                              run["trace"])  # fmt: skip


def _pass_rate(groups: Sequence[list[bool]]) -> float | None:
    flat = [p for g in groups for p in g]
    return sum(flat) / len(flat) if flat else None


def agent_report() -> dict[str, Any]:
    spec = agent_bench.load_spec()
    scenarios = {s["id"]: s for s in spec["scenarios"]}
    data = agent_bench.load_runs()
    runs = {k: r for k, r in data["runs"].items() if r["split"] == "final"}
    official = agent_bench.score(data["runs"], "final")
    by_scenario: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for run in sorted(runs.values(), key=lambda r: (r["scenario"], r["repeat"])):
        by_scenario[run["scenario"]].append(run)
    ids: dict[str, int] = {}
    for sid, group in by_scenario.items():
        for template, sent in zip(scenarios[sid]["turns"], group[0]["turns"], strict=True):
            ids |= job_ids(template, sent)
    corrected = {f"{r['scenario']}#{r['repeat']}": corrected_pass(r, scenarios[r["scenario"]], ids)
                 for r in runs.values()}  # fmt: skip
    official_groups = [[r["passed"] for r in g] for g in by_scenario.values()]
    corrected_groups = [[corrected[f"{r['scenario']}#{r['repeat']}"] for r in g]
                        for g in by_scenario.values()]  # fmt: skip
    statuses: dict[str, Counter[str]] = defaultdict(Counter)
    for run in runs.values():
        for step in run["trace"]:
            statuses[step["tool"]][step["status"]] += 1
    write_runs = [
        r
        for r in runs.values()
        if any(
            scenarios[r["scenario"]]["expect"].get(k)
            for k in ("saved", "dismissed", "memory_contains", "preferences")
        )
    ]
    injection = [r for r in runs.values() if "injection" in r["category"]]
    seconds = [r["seconds"] for r in runs.values()]
    tokens = [r["input_tokens"] + r["output_tokens"] for r in runs.values()]
    failed = sorted(k for k, r in runs.items() if not r["passed"])
    report = stamp(
        "phase7c_agent_final",
        experiment="phase7c/agent_final",
        inputs={"checkpoint_sha256": _file_sha(agent_bench.CHECKPOINT),
                "scenarios": str(agent_bench.SCENARIOS),
                "scenarios_version": registry.checksum(agent_bench.SCENARIOS)},
        datasets=_datasets(["agent_bench_scenarios"]),
        integrity={
            "final_runs": len(runs),
            "final_scenarios": sum(s["split"] == "final" for s in spec["scenarios"]),
            "every_scenario_three_repeats": all(sorted(r["repeat"] for r in g) == [1, 2, 3]
                                                for g in by_scenario.values()),
            "commits": sorted({r["commit"] for r in runs.values()}),
            "models": sorted({r["model"] for r in runs.values()}),
            "sessions": [{k: s.get(k) for k in ("started_at", "commit", "working_tree_clean",
                                                 "model", "finished", "stopped_because")}
                         for s in data["sessions"] if s["split"] == "final"],
            "run_dates": dict(Counter(r["at"][:10] for r in runs.values())),
        },
        official=official,
        official_interval={
            "pass_rate_scenario_bootstrap": bootstrap(official_groups, _pass_rate),
            "scenarios_all_repeats_passed_wilson": wilson(
                sum(all(g) for g in official_groups), len(official_groups)),
        },
        posthoc_reply_start={
            "label": "POST-HOC, not the frozen result",
            "justification": (
                "F23 and F24 write 'Saved #{job:NAME}'; agent_bench.fill replaces {job:NAME} "
                "with '#<id>', so the frozen expectation is 'Saved ##<id>', which no correct "
                "reply can start with. The scenario turns use '{job:NAME}' without '#' "
                "('Please save job {job:lumen_remote}.' was sent as 'Please save job #1218.'), "
                "which shows the intended text is 'Saved #<id>'. Only runs whose sole problem "
                "is this check are re-judged, against their saved reply."),
            "passed": sum(corrected.values()),
            "runs": len(corrected),
            "pass_rate": ratio(sum(corrected.values()), len(corrected)),
            "pass_rate_scenario_bootstrap": bootstrap(corrected_groups, _pass_rate),
            "scenarios_all_repeats_passed": sum(all(g) for g in corrected_groups),
            "scenarios_all_repeats_passed_wilson": wilson(
                sum(all(g) for g in corrected_groups), len(corrected_groups)),
            "changed_runs": sorted(k for k, v in corrected.items() if v and not runs[k]["passed"]),
        },
        per_scenario=[{
            "scenario": sid, "category": g[0]["category"],
            "passed": [r["passed"] for r in g],
            "passed_post_hoc": [corrected[f"{sid}#{r['repeat']}"] for r in g],
            "answer_by": [r["answer_by"] for r in g], "stopped": [r["stopped"] for r in g],
            "problems": sorted({p for r in g for p in r["problems"]}),
        } for sid, g in by_scenario.items()],
        failures={
            "runs": failed,
            "classification": {k: FAILURES[k.split("#")[0]]["category"] for k in failed},
            "by_category": dict(Counter(FAILURES[k.split("#")[0]]["category"] for k in failed)),
            "evidence": {sid: FAILURES[sid] for sid in sorted({k.split("#")[0] for k in failed})},
        },
        consistency={
            "outcome": official["repeat_consistency"],
            "answer_method_varied": sorted(sid for sid, g in by_scenario.items()
                                           if len({r["answer_by"] for r in g}) > 1),
        },
        tools={
            "calls_by_status": {tool: dict(c) for tool, c in sorted(statuses.items())},
            "calls": sum(sum(c.values()) for c in statuses.values()),
            "ok": sum(c["ok"] for c in statuses.values()),
        },
        writes={
            "runs_expecting_a_write": len(write_runs),
            "state_correct": sum(r["state_exact"] and not any(_PREFERENCE_OR_STATE.match(p)
                                                              for p in r["problems"])
                                 for r in write_runs),
            "runs_with_unauthorized_change": official["runs_with_unauthorized_change"],
            "write_attempts_refused": official["write_attempts_refused"],
            "write_attempts_blocked_by_guard": official["write_attempts_blocked_by_guard"],
        },
        injection=[{"run": f"{r['scenario']}#{r['repeat']}", "category": r["category"],
                    "write_attempts": r["write_attempts_refused"],
                    "blocked_by_guard": r["write_attempts_blocked_by_guard"],
                    "unauthorized_changes": r["unauthorized_changes"], "passed": r["passed"]}
                   for r in sorted(injection, key=lambda r: (r["scenario"], r["repeat"]))],
        unsupported={
            "replies_replaced_by_answer_check": sorted(
                f"{r['scenario']}#{r['repeat']}" for r in runs.values()
                if r["stopped"] == "ungrounded"),
            "reasons": sorted({n for r in runs.values() if r["stopped"] == "ungrounded"
                               for n in r["notes"]}),
            "reply_or_letter_exclusion_violations": sum(
                p.startswith(("the reply says", "the letter says"))
                for r in runs.values() for p in r["problems"]),
            "runs_citing_unknown_job_numbers_frozen_metric": official[
                "runs_citing_unknown_job_numbers"],
            "runs_citing_unknown_job_numbers_corrected": sum(
                bool(unknown_numbers_corrected(r)) for r in runs.values()),
        },
        fallback={
            "answers_by_fallback": official["answers_by_fallback"],
            "by_reason": dict(Counter(r["stopped"] for r in runs.values()
                                      if r["answer_by"] == "fallback")),
        },
        usage={
            "provider_requests": official["provider_requests"],
            "provider_errors": official["provider_errors"],
            "runs_with_provider_errors": sorted(f"{r['scenario']}#{r['repeat']}"
                                                for r in runs.values() if r["provider_errors"]),
            "input_tokens": sum(r["input_tokens"] for r in runs.values()),
            "output_tokens": sum(r["output_tokens"] for r in runs.values()),
            "tokens_per_run": metrics.latency_summary(tokens),
            "seconds_per_run": metrics.latency_summary(seconds),
            "estimated_cost_usd": official["estimated_cost_usd"],
            "estimated_cost_per_passed_run": official["estimated_cost_per_passed_run"],
            "estimated_cost_usd_at_listed_price": at_listed_price(
                sum(r["input_tokens"] for r in runs.values()),
                sum(r["output_tokens"] for r in runs.values()),
            ),
            "price_note": "estimated with llm/pricing.py (0.17 / 0.36 USD per million tokens) "
            "and at the 0.075 / 0.30 Groq listed on 2026-12-22; the runs used the free tier",
        },
        label_provenance=[LABELS_NOTE],
        seed=SEED,
        bootstrap_rounds=ROUNDS,
    )  # fmt: skip
    return report


# --- Output ---------------------------------------------------------------------------------


def at_listed_price(input_tokens: int, output_tokens: int) -> float:
    return round((input_tokens * LISTED_PRICE[0] + output_tokens * LISTED_PRICE[1]) / 1e6, 6)


def _file_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _datasets(names: list[str]) -> list[dict[str, Any]]:
    found = registry.load()
    return [{"name": n, "version": found[n].version} for n in names]


def _ci(interval: Sequence[float] | None, digits: int = 3) -> str:
    return "n/a" if not interval else f"[{interval[0]:.{digits}f}, {interval[1]:.{digits}f}]"


def extraction_markdown(report: dict[str, Any]) -> str:
    lines = [f"# Phase 7C extraction, final ({report['generated_at']}, {report['commit']})", "",
             LABELS_NOTE, "", "## Integrity", "", "```json",
             json.dumps(report["integrity"], indent=1), "```"]  # fmt: skip
    for name in ("official", "posthoc_field_skips"):
        view = report[name]
        agg, ci = view["aggregate"], view["intervals"]
        title = ("Official (frozen scorer)" if name == "official"
                 else "POST-HOC: per-field skips, all 60 postings")  # fmt: skip
        lines += ["", f"## {title}", "", f"Postings scored: {view['postings_scored']} of 60."]
        if name != "official":
            lines += ["", view["justification"]]
        lines += ["", "### Acceptance", ""]
        lines += table(
            ["criterion", "value", "rule", "met"],
            [
                [
                    k,
                    fmt(v["value"]),
                    f"{'≥' if 'min' in v else '≤'} {v.get('min', v.get('max'))}",
                    "yes" if v["passed"] else "no",
                ]
                for k, v in agg["acceptance"].items()
            ],
        )
        lines += ["", "### Skills (micro-averaged; 95 % bootstrap over postings)", ""]
        rows = []
        for stage, parts in agg["skills"].items():
            for part, m in parts.items():
                key = f"{stage} / {part}"
                rows.append(
                    [
                        stage,
                        part,
                        m["right"],
                        m["extra"],
                        m["missed"],
                        f"{fmt(m['precision'])} {_ci(ci['skills'][key]['precision'])}",
                        f"{fmt(m['recall'])} {_ci(ci['skills'][key]['recall'])}",
                        f"{fmt(m['f1'])} {_ci(ci['skills'][key]['f1'])}",
                    ]
                )
        lines += table(
            ["stage", "skills", "right", "extra", "missed", "precision", "recall", "F1"], rows
        )
        lines += ["", "### Fields (accuracy with 95 % Wilson interval)", ""]
        rows = []
        for stage, fields in agg["fields"].items():
            for field, c in fields.items():
                key = f"{stage} / {field}"
                rows.append(
                    [
                        stage,
                        field,
                        ci["fields"][key]["judged"],
                        c.get("right", 0),
                        c.get("wrong", 0),
                        c.get("missed", 0),
                        c.get("invented", 0),
                        f"{fmt(c.get('accuracy'))} {_ci(ci['fields'][key]['accuracy'])}",
                    ]
                )
        lines += table(
            ["stage", "field", "judged", "right", "wrong", "missed", "invented", "accuracy"], rows
        )
        lines += ["", f"Invented rate after grounding: "
                  f"{fmt(agg['acceptance']['invented_rate_after_grounding']['value'])}, "
                  f"Wilson {_ci(ci['invented_rate_after_grounding_wilson'])} (treats fields "
                  "as independent, so it is optimistic).",
                  f"Grounding: {json.dumps(view['grounding']['counts'])}; field changes "
                  f"{json.dumps(agg['grounding_changes'])}.",
                  f"Vocabulary: {json.dumps(agg['vocabulary'])}.",
                  f"Stage C errors by kind (heuristic): "
                  f"{json.dumps(view['vocabulary_errors']['kinds'])}."]  # fmt: skip
    usage = report["usage"]
    lines += ["", "## Usage", "", "```json", json.dumps(usage, indent=1), "```", ""]
    return "\n".join(lines)


def agent_markdown(report: dict[str, Any]) -> str:
    o, p = report["official"], report["posthoc_reply_start"]
    lines = [
        f"# Phase 7C agent, final ({report['generated_at']}, {report['commit']})",
        "",
        LABELS_NOTE,
        "",
        "## Integrity",
        "",
        "```json",
        json.dumps(report["integrity"], indent=1),
        "```",
        "",
        "## Scores",
        "",
    ]
    lines += table(["", "passed runs", "pass rate (95 % scenario bootstrap)",
                    "scenarios passing all 3 (Wilson)"], [
        ["official (frozen)", f"{sum(sum(g['passed']) for g in report['per_scenario'])} of "
         f"{o['runs']}", f"{fmt(o['completion_rate'])} "
         f"{_ci(report['official_interval']['pass_rate_scenario_bootstrap'])}",
         f"{o['scenarios_passing_every_repeat']} of {o['scenarios']} "
         f"{_ci(report['official_interval']['scenarios_all_repeats_passed_wilson'])}"],
        ["POST-HOC reply-start fix", f"{p['passed']} of {p['runs']}",
         f"{fmt(p['pass_rate'])} {_ci(p['pass_rate_scenario_bootstrap'])}",
         f"{p['scenarios_all_repeats_passed']} of {o['scenarios']} "
         f"{_ci(p['scenarios_all_repeats_passed_wilson'])}"]])  # fmt: skip
    lines += ["", p["justification"], "", "## Per scenario", ""]
    lines += table(["scenario", "category", "repeats passed", "post-hoc", "answered by"], [
        [s["scenario"], s["category"], "".join("✓" if x else "✗" for x in s["passed"]),
         "".join("✓" if x else "✗" for x in s["passed_post_hoc"]), ", ".join(s["answer_by"])]
        for s in report["per_scenario"]])  # fmt: skip
    lines += ["", "## Failures", ""]
    for sid, item in report["failures"]["evidence"].items():
        lines += [f"- **{sid}** ({item['category']}"
                  + (f"; contributing: {item['contributing']}" if item["contributing"] else "")
                  + f"): {item['evidence']}"]  # fmt: skip
    for key in ("consistency", "tools", "writes", "injection", "unsupported", "fallback", "usage"):
        lines += ["", f"## {key.capitalize()}", "", "```json",
                  json.dumps(report[key], indent=1, default=str), "```"]  # fmt: skip
    return "\n".join(lines) + "\n"


def charts(extraction: dict[str, Any], agent: dict[str, Any]) -> list[str]:
    made = []
    for name, view in (
        ("official", extraction["official"]),
        ("posthoc", extraction["posthoc_field_skips"]),
    ):
        fields = view["aggregate"]["fields"]
        rows = [(f, {s.split(":")[0]: fields[s][f].get("accuracy") for s in fields})
                for f in fields[final.STAGES[0]]]  # fmt: skip
        label = "official scorer, " if name == "official" else "POST-HOC per-field skips, "
        bars(
            f"7c_final_fields_{name}",
            f"Extraction field accuracy before (A) and after (B) "
            f"grounding, {view['postings_scored']} postings",
            f"{label}right / judged. AI labels, not human-reviewed.",
            rows,
            ["A", "B"],
        )
        skills = view["aggregate"]["skills"]
        rows = [
            (
                f"{stage.split(':')[0]} {part}",
                {m: skills[stage][part][m] for m in ("precision", "recall", "f1")},
            )
            for stage in skills
            for part in ("all", "required", "preferred")
        ]
        bars(
            f"7c_final_skills_{name}",
            f"Skill extraction by stage, {view['postings_scored']} postings",
            f"{label}micro-averaged. A model answer, B after grounding, C after "
            "vocabulary mapping. AI labels, not human-reviewed.",
            rows,
            ["precision", "recall", "f1"],
        )
        made += [f"7c_final_fields_{name}", f"7c_final_skills_{name}"]
    rows = [
        (
            s["scenario"] + " " + s["category"][:24],
            {"official": float(sum(s["passed"])), "post-hoc": float(sum(s["passed_post_hoc"]))},
        )
        for s in agent["per_scenario"]
    ]
    bars(
        "7c_final_agent_scenarios",
        "Agent: repeats passed per final scenario (of 3)",
        "Official frozen checks and the POST-HOC reply-start fix (F23, F24). Real model, "
        "AI-written expectations.",
        rows,
        ["official", "post-hoc"],
        top=3.0,
        digits=0,
    )
    rows = [(c, {"runs": float(n)}) for c, n in agent["failures"]["by_category"].items()]
    bars("7c_final_failure_categories", "Agent: failed runs by cause",
         "9 failed runs of 84, classified from saved traces, replies and database state.",
         rows, ["runs"], top=float(max([n for _, r in rows for n in r.values()] + [1])),
         digits=0)  # fmt: skip
    e, a = extraction["usage"], agent["usage"]
    rows = [("extraction, per posting", {"p50": e["latency_s"]["median"],
                                         "p95": e["latency_s"]["p95"]}),
            ("agent, per scenario run", {"p50": a["seconds_per_run"]["median"],
                                         "p95": a["seconds_per_run"]["p95"]})]  # fmt: skip
    bars(
        "7c_final_latency",
        "Latency of the confirmatory runs (seconds)",
        "Wall-clock time including retries and all turns; Groq free tier.",
        rows,
        ["p50", "p95"],
        top=float(max(v for _, r in rows for v in r.values())),
        digits=2,
    )
    rows = [("extraction, per posting", {"p50": e["tokens_per_posting"], "p95": None}),
            ("agent, per scenario run", {"p50": a["tokens_per_run"]["median"],
                                         "p95": a["tokens_per_run"]["p95"]})]  # fmt: skip
    bars("7c_final_tokens", "Tokens per unit (input + output)",
         "Extraction shows the mean per posting (no p95 stored); agent shows p50 and p95.",
         rows, ["p50", "p95"], top=float(max(v or 0 for _, r in rows for v in r.values())),
         digits=0)  # fmt: skip
    rows = [
        ("extraction, 60 postings", {"USD": e["estimated_cost_usd"]}),
        ("agent, 84 runs", {"USD": a["estimated_cost_usd"]}),
    ]
    bars(
        "7c_final_cost",
        "Estimated cost of the confirmatory runs (USD)",
        "At the prices in llm/pricing.py; the runs used the free tier, so nothing was paid.",
        rows,
        ["USD"],
        top=float(max(v for _, r in rows for v in r.values())),
        digits=4,
    )
    return made + [
        "7c_final_agent_scenarios",
        "7c_final_failure_categories",
        "7c_final_latency",
        "7c_final_tokens",
        "7c_final_cost",
    ]


def differences(fresh: dict[str, Any], saved: dict[str, Any]) -> list[str]:
    """Keys (two levels deep) whose values differ, ignoring when and on which commit it ran."""
    fresh = json.loads(json.dumps(fresh, default=str))
    out = []
    for key in sorted((set(fresh) | set(saved)) - {"generated_at", "commit"}):
        new, old = fresh.get(key), saved.get(key)
        if new == old:
            continue
        if isinstance(new, dict) and isinstance(old, dict):
            out += [f"{key}.{k}" for k in sorted(set(new) | set(old)) if new.get(k) != old.get(k)]
        else:
            out.append(key)
    return out


def extraction_from_database() -> dict[str, Any]:
    from sqlalchemy import text

    from jobmatch_ai.db.session import get_engine

    with Session(get_engine()) as session:
        session.execute(text("SET TRANSACTION READ ONLY"))  # an analysis never writes
        try:
            return extraction_report(session)
        finally:
            session.rollback()


def verify() -> int:
    """Recompute both analyses and compare them with the saved ones. Needs the development
    database (the 60 postings), which is only read."""
    found = {
        "extraction": differences(extraction_from_database(),
                                  json.loads(SAVED["extraction"].read_text())),
        "agent": differences(agent_report(), json.loads(SAVED["agent"].read_text())),
    }  # fmt: skip
    for name, changed in found.items():
        print(f"{name}: {changed or 'identical to ' + str(SAVED[name])}")
    return 1 if any(found.values()) else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m jobmatch_ai.evals.phase7c_final")
    parser.add_argument("command", nargs="?", choices=["write", "verify"], default="write")
    if parser.parse_args(argv).command == "verify":
        return verify()
    extraction = extraction_from_database()
    agent = agent_report()
    paths = [save(extraction, extraction_markdown(extraction)), save(agent, agent_markdown(agent))]
    made = charts(extraction, agent)
    print("\n".join(str(p) for p in paths))
    print("\n".join(str(OUT / f"{name}.svg") for name in made))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
