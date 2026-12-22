"""Phase 7B recommendation benchmark: 25 invented candidates, three kinds of relevance.

  uv run python -m jobmatch_ai.evals.run --suite recommendation_benchmark --snapshot ID
  uv run python -m jobmatch_ai.evals.recommendation_benchmark pool --out FILE [--stage 2]

Every compared ranking orders the same candidates: the pool the production ranking collects for
a profile (nearest jobs by meaning plus jobs sharing skills). Only the scoring differs.

A judgement is five facts about a pair (evals/data/recommendation_labels_7b_ai.json):
  role    2 the wanted kind of work, 1 related, 0 another profession
  place   ok / bad / unknown    the candidate's places and remote wish
  pay     ok / bad / unknown    the candidate's salary floor, same currency only
  level   ok / off / unknown    off = two or more steps away
  skills  ok / partial / no / unknown   the posting's requirements against the profile's skills

From them, graded 0-2 and scored separately:
  A role        relevance to the wanted kind of work
  B practical   role, but 0 if the place or the pay is known not to suit
  C qualified   role if level and skills are known to fit, one less if either is unknown,
                0 if either is known not to fit
  fit           Phase 4B's grade (role, 0 for a bad place, one less for an off level)

Everything runs in one transaction that is rolled back. The 60 reserved extraction postings are
left out of every candidate pool.
"""

import argparse
import json
import random
import time
from collections.abc import Callable, Iterable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from statistics import fmean
from types import SimpleNamespace
from typing import Any, cast

import numpy as np
from sqlalchemy import select, tuple_
from sqlalchemy.orm import Session

from jobmatch_ai.db.models import Job, JobEmbedding, Source, User
from jobmatch_ai.evals import compare, metrics
from jobmatch_ai.evals.extraction_eval import language
from jobmatch_ai.evals.recommendation_eval import _original, _rank, similarity
from jobmatch_ai.evals.snapshot import restore_features
from jobmatch_ai.llm.embeddings import Embedder
from jobmatch_ai.profile.models import CandidateProfile
from jobmatch_ai.profile.store import save_profile
from jobmatch_ai.recommendations.features import JobFeatures, Values, location_fit
from jobmatch_ai.recommendations.interactions import record
from jobmatch_ai.recommendations.scoring import NEUTRAL, TYPICAL
from jobmatch_ai.recommendations.service import Scored, rank_jobs
from jobmatch_ai.recommendations.weights import DEFAULT_WEIGHTS

__all__ = ["DEFAULT_WEIGHTS", "evaluate"]

DATA = Path("evals/data")
PROFILES = DATA / "recommendation_benchmark_profiles.json"
OLD_LABELS = DATA / "recommendation_labels_ai_v2.json"
LABELS = DATA / "recommendation_labels_7b_ai.json"
HOLDOUT = DATA / "extraction_holdout.json"
K = 10
CAP = 2
NOW = datetime(2026, 12, 22, 12, tzinfo=UTC)  # freshness is measured from here in every run
DIMENSIONS = ("role", "practical", "qualified", "fit")
FEATURES = tuple(DEFAULT_WEIGHTS)
GROUPS = {
    "similarity only": ("semantic",),
    "similarity + skills": ("semantic", "required_skills", "preferred_skills"),
    "similarity + preferences": ("semantic", "location", "salary"),
    "similarity + skills + level": ("semantic", "required_skills", "preferred_skills", "seniority"),
}
MASKABLE = ("required_skills", "preferred_skills", "salary", "seniority", "remote_type", "location")
MASK_RATES = (0.25, 0.5, 1.0)
MASK_SEEDS = range(5)
STRATEGIES = ("production", "pessimistic", "renormalise")
FEEDBACK_SEEDS = (0, 1, 2)
FEEDBACK_EACH = 3
MAIN = ("vector", "original formula", "weighted")

Label = tuple[int, str, str, str, str]


# --- Labels ---------------------------------------------------------------------------------


def load_labels(old: Path = OLD_LABELS, new: Path = LABELS) -> dict[str, dict[str, Label]]:
    """Phase 4B's three facts get pay and skills 'unknown'; they were never judged."""
    merged: dict[str, dict[str, Label]] = {}
    if old.exists():
        for name, judged in json.loads(old.read_text())["labels"].items():
            for key, (role, place, level) in judged.items():
                merged.setdefault(name, {})[key] = (role, place, "unknown", level, "unknown")
    if new.exists():
        for name, judged in json.loads(new.read_text())["labels"].items():
            for key, value in judged.items():
                merged.setdefault(name, {}).setdefault(key, cast(Label, tuple(value)))
    return merged


def grade(label: Label, dimension: str) -> int:
    role, place, pay, level, skills = label
    if dimension == "role":
        return role
    if dimension == "practical":
        return 0 if "bad" in (place, pay) else role
    if dimension == "fit":
        return 0 if place == "bad" else max(0, role - (level == "off"))
    if level == "off" or skills == "no":
        return 0
    return role if level == "ok" and skills in ("ok", "partial") else max(0, role - 1)


def grades_for(judged: dict[str, Label], ids: dict[str, int]) -> dict[str, dict[int, int]]:
    return {d: {ids[k]: grade(v, d) for k, v in judged.items() if k in ids} for d in DIMENSIONS}


# --- Scoring --------------------------------------------------------------------------------


def scorer(weights: dict[str, float], strategy: str = "production") -> Callable[[Values], float]:
    """How an unknown value counts. production: neutral 0.5, skills at their typical value;
    pessimistic: 0; renormalise: left out, the known features' weights scaled up to 1."""

    def score(values: Values) -> float:
        total = known = 0.0
        for name, weight in weights.items():
            value = values.get(name)
            if value is None:
                if strategy == "renormalise":
                    continue
                value = TYPICAL.get(name, NEUTRAL) if strategy == "production" else 0.0
            total += weight * value
            known += weight
        if strategy == "renormalise":
            return total / known if known else 0.0
        return total

    return score


def ranked(
    scored: Scored,
    score: Callable[[Values], float],
    values: dict[int, Values] | None = None,
    without: Iterable[int] = (),
) -> list[int]:
    values = values or {j: f.values for j, f in scored.features.items()}
    return _rank(scored, lambda item: score(values[item.job.id]), CAP, without=set(without))


def kept(names: Iterable[str]) -> dict[str, float]:
    chosen = set(names)
    return {f: w for f, w in DEFAULT_WEIGHTS.items() if f in chosen}


def system_lists(scored: Scored) -> dict[str, list[int]]:
    """Every compared scoring, on the same candidates. Dropping a feature and scaling the others
    back to a sum of 1 gives the same order as dropping it, so the order is all that is used."""
    profile = scored.candidate.profile
    lists = {
        "vector": _rank(scored, similarity, None),
        "original formula": _rank(scored, _original(profile), CAP),
        "weighted": ranked(scored, scorer(DEFAULT_WEIGHTS)),
        "weighted, unknown = 0": ranked(scored, scorer(DEFAULT_WEIGHTS, "pessimistic")),
        "weighted, unknown left out": ranked(scored, scorer(DEFAULT_WEIGHTS, "renormalise")),
    }
    for feature in FEATURES:
        lists[f"without {feature}"] = ranked(scored, scorer(kept(set(FEATURES) - {feature})))
    for name, features in GROUPS.items():
        lists[name] = ranked(scored, scorer(kept(features)))
    return lists


# --- Missing data ---------------------------------------------------------------------------


def masked(item: JobFeatures, feature: str, profile: CandidateProfile) -> Values:
    values = dict(item.values)
    if feature in ("remote_type", "location"):
        job = SimpleNamespace(remote_type=item.job.remote_type, location=item.job.location)
        setattr(job, feature, None)
        values["location"] = location_fit(cast(Job, job), profile)
    else:
        values[feature] = None
    return values


def known(item: JobFeatures, feature: str) -> bool:
    if feature in ("remote_type", "location"):
        return getattr(item.job, feature) is not None
    return item.values.get(feature) is not None


def mask_rows(
    scored: Scored, name: str, grades: dict[str, dict[int, int]], groups: dict[str, set[int]]
) -> list[dict[str, Any]]:
    """Hide a feature on some jobs that have it, rank again, and compare with the full data.
    Random hiding at several rates, and hiding concentrated in one group (a source, a language)
    against hiding the same number of jobs at random."""
    profile = scored.candidate.profile
    pool = [j for j in scored.found_by if j in scored.features]
    full = ranked(scored, scorer(DEFAULT_WEIGHTS))
    rows = []

    def measure(feature: str, hidden: set[int], **about: Any) -> None:
        values = {
            j: masked(scored.features[j], feature, profile) if j in hidden
            else scored.features[j].values
            for j in pool
        }  # fmt: skip
        for strategy in STRATEGIES:
            found = ranked(scored, scorer(DEFAULT_WEIGHTS, strategy), values)
            rows.append(
                {
                    "profile": name, "feature": feature, "strategy": strategy, **about,
                    "hidden": len(hidden), "overlap@10": len(set(found) & set(full)) / K,
                    **{f"ndcg_{d}": metrics.ndcg_at_k(found, grades[d], K) for d in DIMENSIONS},
                }
            )  # fmt: skip

    for feature in MASKABLE:
        have = sorted(j for j in pool if known(scored.features[j], feature))
        if not have:
            continue
        for rate in MASK_RATES:
            for seed in MASK_SEEDS if rate < 1 else (0,):
                rng = random.Random(f"{name}:{feature}:{rate}:{seed}")
                hidden = set(rng.sample(have, max(1, round(rate * len(have)))))
                measure(feature, hidden, kind="random", rate=rate, seed=seed)
        for group, members in groups.items():
            inside = [j for j in have if j in members]
            if not inside:
                continue
            measure(feature, set(inside), kind=f"all of {group}", rate=None, seed=None)
            for seed in MASK_SEEDS:
                rng = random.Random(f"{name}:{feature}:{group}:{seed}")
                same = set(rng.sample(have, len(inside)))
                measure(feature, same, kind=f"random, as many as {group}", rate=None, seed=seed)
    return rows


# --- One candidate --------------------------------------------------------------------------


def new_user(session: Session, embedder: Embedder, email: str, data: dict[str, Any]) -> int:
    user = User(email=email)
    session.add(user)
    session.flush()
    save_profile(session, user.id, CandidateProfile.model_validate(data), embedder)
    return user.id


def choose_feedback(name: str, seed: int, practical: dict[int, int]) -> tuple[list[int], list[int]]:
    """Up to three jobs the simulated person would save (practical 2) and three they would
    dismiss (practical 0), at random among judged jobs any main system showed."""
    order = sorted(practical)
    random.Random(f"{name}:{seed}").shuffle(order)
    good = [j for j in order if practical[j] == 2][:FEEDBACK_EACH]
    return good, [j for j in order if practical[j] == 0][:FEEDBACK_EACH]


def centroid_closeness(
    session: Session, model: str, found: list[int], liked: list[int]
) -> float | None:
    if not liked or not found:
        return None
    rows = {
        job_id: vector
        for job_id, vector in session.execute(
            select(JobEmbedding.job_id, JobEmbedding.embedding).where(
                JobEmbedding.job_id.in_([*found, *liked]), JobEmbedding.model_name == model
            )
        )
    }
    center = np.mean([np.asarray(rows[j], dtype=float) for j in liked], axis=0)
    center /= np.linalg.norm(center)
    return fmean(float(np.asarray(rows[j], dtype=float) @ center) for j in found if j in rows)


def personalisation(
    session: Session,
    embedder: Embedder,
    name: str,
    data: dict[str, Any],
    cold: Scored,
    grades: dict[str, dict[int, int]],
    conditions: Sequence[Any],
) -> tuple[list[dict[str, Any]], dict[str, list[int]]]:
    """Cold start against positive, negative and combined simulated decisions. The decided jobs
    leave the lists and the ideal order alike, so they are never scored."""
    cold_lists = system_lists(cold)
    main = {j for s in MAIN for j in cold_lists[s]}
    practical = {j: g for j, g in grades["practical"].items() if j in main}
    cold_weighted = ranked(cold, scorer(DEFAULT_WEIGHTS))
    rows, lists = [], {}
    for seed in FEEDBACK_SEEDS:
        good, bad = choose_feedback(name, seed, practical)
        for condition, liked, dismissed in (
            ("positive", good, []),
            ("negative", [], bad),
            ("combined", good, bad),
        ):
            if len(liked) + len(dismissed) < FEEDBACK_EACH:
                rows.append({"profile": name, "seed": seed, "condition": condition,
                             "excluded": "too few judged jobs to simulate"})  # fmt: skip
                continue
            user_id = new_user(session, embedder, f"{name}-{condition}-{seed}@eval.invalid", data)
            for job_id in liked:
                record(session, user_id, job_id, "save")
            for job_id in dismissed:
                record(session, user_id, job_id, "dismiss")
            started = time.perf_counter()
            after = rank_jobs(session, user_id, embedder, conditions=conditions, now=NOW)
            elapsed = (time.perf_counter() - started) * 1000
            removed = {*liked, *dismissed}
            control = ranked(cold, scorer(DEFAULT_WEIGHTS), without=removed)
            left = {d: {j: g for j, g in grades[d].items() if j not in removed} for d in DIMENSIONS}
            lists[f"personalised {condition} {seed}"] = after.job_ids
            rows.append(
                {
                    "profile": name, "seed": seed, "condition": condition,
                    "saved": len(liked), "dismissed": len(dismissed), "latency_ms": elapsed,
                    "personalised": {f"ndcg_{d}": metrics.ndcg_at_k(after.job_ids, left[d], K)
                                     for d in DIMENSIONS},
                    "control": {f"ndcg_{d}": metrics.ndcg_at_k(control, left[d], K)
                                for d in DIMENSIONS},
                    "unjudged": sum(j not in grades["role"] for j in after.job_ids),
                    "overlap_with_cold@10": len(set(after.job_ids) & set(cold_weighted)) / K,
                    "control_overlap_with_cold@10": len(set(control) & set(cold_weighted)) / K,
                    "closeness_to_saved": centroid_closeness(
                        session, embedder.model_name, after.job_ids, liked),
                    "control_closeness_to_saved": centroid_closeness(
                        session, embedder.model_name, control, liked),
                    "factors": after.weights.factors,
                }
            )  # fmt: skip
    return rows, lists


def list_metrics(found: list[int], grades: dict[str, dict[int, int]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for d in DIMENSIONS:
        out[f"ndcg_{d}@5"] = metrics.ndcg_at_k(found, grades[d], 5)
        out[f"ndcg_{d}@10"] = metrics.ndcg_at_k(found, grades[d], 10)
        out[f"ndcg_{d}@10_judged_only"] = metrics.ndcg_at_k(found, grades[d], 10, judged_only=True)
        out[f"precision_{d}@10"] = metrics.precision_at_k(found, grades[d], 10, min_grade=2)
        out[f"recall_{d}@10"] = metrics.recall_at_k(found, grades[d], 10, min_grade=2)
    out["unjudged@10"] = sum(j not in grades["role"] for j in found)
    return out


def facts(found: list[int], judged: dict[int, Label]) -> dict[str, float | None]:
    """Shares of the top 10 with a fact known to be wrong (or unknown)."""
    rows = [judged[j] for j in found if j in judged]
    if not rows:
        return {}
    n = len(rows)
    return {
        "other_profession": sum(r[0] == 0 for r in rows) / n,
        "place_bad": sum(r[1] == "bad" for r in rows) / n,
        "pay_bad": sum(r[2] == "bad" for r in rows) / n,
        "level_off": sum(r[3] == "off" for r in rows) / n,
        "skills_no": sum(r[4] == "no" for r in rows) / n,
        "place_unknown": sum(r[1] == "unknown" for r in rows) / n,
    }


# --- The whole benchmark --------------------------------------------------------------------


class Context:
    """Users, labels and job keys for one run, set up once."""

    def __init__(self, session: Session, embedder: Embedder) -> None:
        self.session, self.embedder = session, embedder
        document = json.loads(PROFILES.read_text())
        self.profiles: dict[str, dict[str, Any]] = document["profiles"]
        self.split = {n: s for s, names in document["splits"].items() for n in names}
        self.labels = load_labels()
        self.keys = {
            job_id: f"{source}:{external}"
            for job_id, source, external in session.execute(
                select(Job.id, Source.name, Job.external_id).join(Source)
            )
        }
        self.ids = {key: job_id for job_id, key in self.keys.items()}
        reserved = [tuple(k.split(":", 1)) for k in json.loads(HOLDOUT.read_text())["postings"]]
        holdout = (
            select(Job.id).join(Source).where(tuple_(Source.name, Job.external_id).in_(reserved))
        )
        self.conditions = [Job.id.not_in(holdout)]
        self.users = {
            name: new_user(session, embedder, f"{name}@eval.invalid", data)
            for name, data in self.profiles.items()
        }

    def cold(self, name: str) -> Scored:
        return rank_jobs(
            self.session, self.users[name], self.embedder, personalised=False,
            conditions=self.conditions, now=NOW,
        )  # fmt: skip

    def grades(self, name: str) -> dict[str, dict[int, int]]:
        return grades_for(self.labels.get(name, {}), self.ids)

    def judged(self, name: str) -> dict[int, Label]:
        return {self.ids[k]: v for k, v in self.labels.get(name, {}).items() if k in self.ids}


def to_keys(context: Context, lists: dict[str, list[int]]) -> dict[str, list[str]]:
    return {s: [context.keys[j] for j in found] for s, found in lists.items()}


def pool(context: Context, stage: int, before: dict[str, Any] | None) -> dict[str, list[str]]:
    """Jobs still to judge, per candidate, shuffled. Stage 1: every scoring, now and (with
    `before`) on the frozen features. Stage 2: the personalised lists, which need stage 1's
    judgements to simulate decisions."""
    found: dict[str, set[int]] = {name: set() for name in context.profiles}
    for name in context.profiles:
        scored = context.cold(name)
        if stage == 1:
            found[name] |= {j for f in system_lists(scored).values() for j in f}
        else:
            _, lists = personalisation(
                context.session, context.embedder, name, context.profiles[name], scored,
                context.grades(name), context.conditions,
            )  # fmt: skip
            found[name] |= {j for f in lists.values() for j in f}
    if stage == 1 and before is not None:
        restore_features(context.session, before)
        for name in context.profiles:
            found[name] |= {j for f in system_lists(context.cold(name)).values() for j in f}
    todo = {}
    for name, jobs in found.items():
        missing = sorted(
            context.keys[j] for j in jobs if context.keys[j] not in context.labels.get(name, {})
        )
        random.Random(name).shuffle(missing)
        if missing:
            todo[name] = missing
    return todo


def _groups(session: Session, job_ids: set[int]) -> dict[str, set[int]]:
    rows = session.execute(
        select(Job.id, Source.name, Job.title, Job.description)
        .join(Source)
        .where(Job.id.in_(job_ids))
    )
    groups: dict[str, set[int]] = {"source jobicy": set(), "German postings": set()}
    for job_id, source, title, description in rows:
        if source == "jobicy":
            groups["source jobicy"].add(job_id)
        if language(f"{title}\n{description}") == "German":
            groups["German postings"].add(job_id)
    return groups


def run_state(context: Context, name: str, scored: Scored) -> dict[str, Any]:
    lists = system_lists(scored)
    grades, judged = context.grades(name), context.judged(name)
    pool_ids = [j for j in scored.found_by if j in scored.features]
    return {
        "lists": to_keys(context, lists),
        "metrics": {s: list_metrics(found, grades) for s, found in lists.items()},
        "facts": {s: facts(found, judged) for s in MAIN for found in [lists[s]]},
        "candidates": len(pool_ids),
        "found_by_skills": sum("skills" in scored.found_by[j] for j in pool_ids),
        "top10_with_known_skills": {
            s: sum(scored.features[j].values["required_skills"] is not None for j in lists[s]) / K
            for s in MAIN
        },
        "top10_explained_by_a_matched_skill": {
            s: sum(
                bool(scored.features[j].matched_required or scored.features[j].matched_preferred)
                for j in lists[s]
            )
            / K
            for s in MAIN
        },  # fmt: skip
        "companies": {
            s: metrics.distinct_groups(found, {j: scored.features[j].job.company_id for j in found})
            for s, found in lists.items()
        },
    }


def evaluate(
    session: Session,
    embedder: Embedder,
    *,
    before: dict[str, Any] | None = None,
    seed: int = 0,
    masking: bool = True,
) -> dict[str, Any]:
    context = Context(session, embedder)
    rows: list[dict[str, Any]] = []
    mask: list[dict[str, Any]] = []
    personal: list[dict[str, Any]] = []
    latency: dict[str, list[float]] = {"vector": [], "weighted": []}
    for name in context.profiles:
        scored = context.cold(name)
        row = {"profile": name, "split": context.split[name], **run_state(context, name, scored)}
        grades = context.grades(name)
        for _ in range(3):
            for system, options in (("vector", {"ranking": "vector", "company_cap": None}),
                                    ("weighted", {"personalised": False})):  # fmt: skip
                started = time.perf_counter()
                rank_jobs(session, context.users[name], embedder, conditions=context.conditions,
                          now=NOW, **options)  # fmt: skip
                latency[system].append((time.perf_counter() - started) * 1000)
        if masking:
            pool_ids = {j for j in scored.found_by if j in scored.features}
            mask += mask_rows(scored, name, grades, _groups(session, pool_ids))
        found, _ = personalisation(
            session, embedder, name, context.profiles[name], scored, grades, context.conditions
        )
        personal += found
        rows.append(row)

    before_rows = []
    if before is not None:
        restore_features(session, before)
        session.expire_all()
        for name in context.profiles:
            before_rows.append({"profile": name, "split": context.split[name],
                                **run_state(context, name, context.cold(name))})  # fmt: skip
    return analyse(context, rows, mask, personal, latency, before_rows, seed)


# --- Analysis -------------------------------------------------------------------------------


def _unit(rows: list[dict[str, Any]], system: str, metric: str) -> dict[str, float | None]:
    return {r["profile"]: r["metrics"][system][metric] for r in rows}


def diversity(context: Context, rows: list[dict[str, Any]], system: str) -> dict[str, Any]:
    lists = [[context.ids[k] for k in r["lists"][system]] for r in rows]
    slots = sum(map(len, lists))
    return {
        "catalogue_coverage": metrics.catalogue_coverage(lists, len(context.keys)),
        "distinct_share": metrics.distinct_share(lists),
        "repetition": 1 - (metrics.distinct_share(lists) or 0.0) if slots else None,
        "companies_in_10": metrics.mean([r["companies"][system] for r in rows]),
    }


def analyse(
    context: Context,
    rows: list[dict[str, Any]],
    mask: list[dict[str, Any]],
    personal: list[dict[str, Any]],
    latency: dict[str, list[float]],
    before_rows: list[dict[str, Any]],
    seed: int,
) -> dict[str, Any]:
    systems = list(rows[0]["metrics"])
    measures = list(rows[0]["metrics"]["weighted"])
    summary = {}
    for split in ("development", "final", "all"):
        part = [r for r in rows if split in ("all", r["split"])]
        summary[split] = {
            "profiles": len(part),
            "systems": {
                s: {m: metrics.mean([r["metrics"][s][m] for r in part]) for m in measures}
                for s in systems
            },  # fmt: skip
        }
    comparisons: dict[str, Any] = {}
    main_pairs = [("weighted", "vector"), ("weighted", "original formula"),
                  ("original formula", "vector")]  # fmt: skip
    for split in ("development", "final", "all"):
        part = [r for r in rows if split in ("all", r["split"])]
        comparisons[split] = {
            f"{a} - {b}": {
                d: compare.paired(_unit(part, a, f"ndcg_{d}@10"), _unit(part, b, f"ndcg_{d}@10"),
                                  seed=seed)
                for d in DIMENSIONS
            }
            for a, b in main_pairs
        }  # fmt: skip
    ablations = {
        f"{s} - weighted": {
            d: compare.paired(_unit(rows, s, f"ndcg_{d}@10"),
                              _unit(rows, "weighted", f"ndcg_{d}@10"), seed=seed)
            for d in DIMENSIONS
        }
        for s in systems if s.startswith(("without", "similarity", "weighted,"))
    }  # fmt: skip
    return {
        "summary": summary,
        "comparisons": comparisons,
        "ablations_all_profiles": ablations,
        "facts_in_top10": {
            s: {
                f: metrics.mean([r["facts"][s].get(f) for r in rows])
                for f in (
                    "other_profession",
                    "place_bad",
                    "pay_bad",
                    "level_off",
                    "skills_no",
                    "place_unknown",
                )
            }
            for s in MAIN
        },  # fmt: skip
        "diversity": {s: diversity(context, rows, s) for s in systems},
        "latency_ms": {
            **{s: metrics.latency_summary(v) for s, v in latency.items()},
            "personalised": metrics.latency_summary(
                [p["latency_ms"] for p in personal if "latency_ms" in p]
            ),
        },
        "masking": summarise_masking(mask),
        "personalisation": summarise_personalisation(personal, seed),
        "coverage_comparison": summarise_coverage(rows, before_rows, seed) if before_rows else None,
        "profiles": rows,
        "personalisation_rows": personal,
        "masking_rows": mask,
    }


def summarise_masking(mask: list[dict[str, Any]]) -> dict[str, Any]:
    """Mean change against the full data with the production treatment, per setting."""
    out: dict[str, Any] = {}
    groups: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
    for row in mask:
        groups.setdefault((row["feature"], row["kind"], row["rate"], row["strategy"]), []).append(
            row
        )
    for (feature, kind, rate, strategy), part in sorted(groups.items(), key=str):
        out.setdefault(feature, []).append(
            {
                "kind": kind, "rate": rate, "strategy": strategy, "runs": len(part),
                "hidden": metrics.mean([p["hidden"] for p in part]),
                "overlap@10": metrics.mean([p["overlap@10"] for p in part]),
                **{f"ndcg_{d}": metrics.mean([p[f"ndcg_{d}"] for p in part]) for d in DIMENSIONS},
            }
        )  # fmt: skip
    return out


def summarise_personalisation(rows: list[dict[str, Any]], seed: int) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for condition in ("positive", "negative", "combined"):
        part = [r for r in rows if r["condition"] == condition and "excluded" not in r]
        if not part:
            continue
        # One unit per candidate: the three seeds of a candidate are averaged first.
        by_profile: dict[str, list[dict[str, Any]]] = {}
        for r in part:
            by_profile.setdefault(r["profile"], []).append(r)

        def avg(
            side: str, metric: str, groups: dict[str, list[dict[str, Any]]] = by_profile
        ) -> dict[str, float | None]:
            return {p: metrics.mean([r[side][metric] for r in rs]) for p, rs in groups.items()}

        out[condition] = {
            "profiles": len(by_profile),
            "runs": len(part),
            "excluded_runs": sum(r["condition"] == condition and "excluded" in r for r in rows),
            **{f"personalised - control, ndcg_{d}@10":
               compare.paired(avg("personalised", f"ndcg_{d}"), avg("control", f"ndcg_{d}"),
                              seed=seed)
               for d in DIMENSIONS},
            "overlap_with_cold@10": metrics.mean([r["overlap_with_cold@10"] for r in part]),
            "control_overlap_with_cold@10":
                metrics.mean([r["control_overlap_with_cold@10"] for r in part]),
            "closeness_to_saved": metrics.mean([r["closeness_to_saved"] for r in part]),
            "control_closeness_to_saved":
                metrics.mean([r["control_closeness_to_saved"] for r in part]),
            "unjudged@10": metrics.mean([r["unjudged"] for r in part]),
        }  # fmt: skip
    return out


def summarise_coverage(
    after: list[dict[str, Any]], before: list[dict[str, Any]], seed: int
) -> dict[str, Any]:
    def unit(rows: list[dict[str, Any]], system: str, metric: str) -> dict[str, float | None]:
        return {r["profile"]: r["metrics"][system][metric] for r in rows}

    out: dict[str, Any] = {}
    for system in MAIN:
        out[system] = {
            **{f"after - before, ndcg_{d}@10":
               compare.paired(unit(after, system, f"ndcg_{d}@10"),
                              unit(before, system, f"ndcg_{d}@10"), seed=seed)
               for d in DIMENSIONS},
            "lists_changed": sum(a["lists"][system] != b["lists"][system]
                                 for a, b in zip(after, before, strict=True)),
            "top10_with_known_skills": {
                "before": metrics.mean([r["top10_with_known_skills"][system] for r in before]),
                "after": metrics.mean([r["top10_with_known_skills"][system] for r in after])},
            "top10_explained_by_a_matched_skill": {
                "before": metrics.mean([r["top10_explained_by_a_matched_skill"][system]
                                        for r in before]),
                "after": metrics.mean([r["top10_explained_by_a_matched_skill"][system]
                                       for r in after])},
        }  # fmt: skip
    out["candidates"] = {
        "before": metrics.mean([r["candidates"] for r in before]),
        "after": metrics.mean([r["candidates"] for r in after]),
        "found_by_skills_before": metrics.mean([r["found_by_skills"] for r in before]),
        "found_by_skills_after": metrics.mean([r["found_by_skills"] for r in after]),
    }
    return out


def main() -> None:
    from jobmatch_ai.config import get_settings
    from jobmatch_ai.db.session import get_engine
    from jobmatch_ai.evals.snapshot import load_features
    from jobmatch_ai.llm.factory import make_embedder

    parser = argparse.ArgumentParser(prog="python -m jobmatch_ai.evals.recommendation_benchmark")
    parser.add_argument("command", choices=["pool"])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--stage", type=int, choices=[1, 2], default=1)
    parser.add_argument("--before", help="snapshot id of frozen features to pool as well")
    args = parser.parse_args()
    with Session(get_engine()) as session:
        context = Context(session, make_embedder(get_settings()))
        before = load_features(args.before) if args.before else None
        todo = pool(context, args.stage, before)
        args.out.write_text(json.dumps(todo, indent=1))
        print({"profiles": len(todo), "pairs": sum(map(len, todo.values()))})
        session.rollback()


if __name__ == "__main__":
    main()
