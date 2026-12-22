"""Does the weighted ranking beat plain similarity? And do a user's decisions help?

  uv run python -m jobmatch_ai.evals.recommendation_eval --pool FILE   # jobs still to judge
  uv run python -m jobmatch_ai.evals.recommendation_eval               # score and save

Ten invented candidates (evals/data/recommendation_profiles.json). Each judgement states three facts
about a pair of candidate and job (evals/data/recommendation_labels_ai_v2.json; version 1,
recommendation_labels_ai.json, is kept for the Phase 4B results):

  role   2 = the wanted kind of job, 1 = a related one, 0 = another profession
  place  ok / bad / unknown, for the candidate's places and remote wish
  level  ok / off / unknown (off = two or more steps away)

Two grades follow from them. `role` looks only at the kind of work, like the original project's
labels. `fit` is what a person would want: 0 if the place is bad, one less if the level is off.

Everything happens in one transaction that is rolled back. The 60 postings reserved for the final
extraction test are left out, so that nobody reads them here.
"""

import argparse
import json
import random
import time
from collections.abc import Callable, Collection
from itertools import combinations
from pathlib import Path
from statistics import fmean, median
from typing import Any

import numpy as np
from sqlalchemy import func, select, tuple_
from sqlalchemy.orm import Session

from jobmatch_ai.config import get_settings
from jobmatch_ai.db.models import Job, JobEmbedding, JobSkill, Source, User
from jobmatch_ai.db.session import get_engine
from jobmatch_ai.evals import results
from jobmatch_ai.evals.metrics import mean, ndcg_at_k, paired_bootstrap, precision_at_k, recall_at_k
from jobmatch_ai.ingest.skills import vocabulary_version
from jobmatch_ai.llm.factory import make_embedder
from jobmatch_ai.profile.models import CandidateProfile
from jobmatch_ai.profile.store import save_profile
from jobmatch_ai.recommendations.features import PROFILE_BAND, SAVED_BAND, JobFeatures, rescale
from jobmatch_ai.recommendations.interactions import record
from jobmatch_ai.recommendations.scoring import cap_per_company, contributions
from jobmatch_ai.recommendations.service import Scored, rank_jobs
from jobmatch_ai.recommendations.weights import DEFAULT_WEIGHTS

DATA = Path("evals/data")
PROFILES, LABELS = (
    DATA / "recommendation_profiles.json",
    DATA / "recommendation_labels_ai_v2.json",
)
HOLDOUT = DATA / "extraction_holdout.json"
K = 10
BOOTSTRAP_SEED = 0  # the unified runner's --seed sets it; feedback choice is seeded by name
FEEDBACK_EACH = 3
PREFERENCES = ("locations", "remote_preference", "salary_floor", "salary_currency")

# The original project's formula, to find out why it lost to plain similarity.
ORIGINAL_BAND = (0.55, 0.75)
ORIGINAL_WEIGHTS = {
    "semantic": 0.35, "required_skills": 0.25, "location": 0.15, "seniority": 0.10,
    "freshness": 0.10, "salary": 0.05,
}  # fmt: skip
ABLATIONS = {
    "no skills": ("required_skills", "preferred_skills"),
    "no seniority": ("seniority",),
    "no location": ("location",),
    "no salary": ("salary",),
    "no freshness": ("freshness",),
}


def original_values(item: JobFeatures, profile: CandidateProfile) -> dict[str, float | None]:
    values = dict(item.values)
    values["semantic"] = rescale(item.similarity, ORIGINAL_BAND)
    wants = profile.remote_preference
    if item.job.remote_type == "remote" and (wants or profile.locations):
        values["location"] = 1.0 if wants in (None, "remote") else 0.7  # wherever it is listed
    if values["required_skills"] is None:
        values["required_skills"] = values["preferred_skills"]
    return values


def _rank(
    scored: Scored,
    score: Callable[[JobFeatures], float],
    cap: int | None,
    limit: int = K,
    without: Collection[int] = (),
) -> list[int]:
    pool = [j for j in scored.found_by if j in scored.features and j not in without]
    ranked = sorted(pool, key=lambda j: (-score(scored.features[j]), j))
    if cap is None:
        return ranked[:limit]
    companies = {j: scored.features[j].job.company_id for j in pool}
    return cap_per_company(ranked, companies, cap, limit)


def similarity(item: JobFeatures) -> float:
    return item.similarity or 0.0


def _original(
    profile: CandidateProfile,
    left_out: tuple[str, ...] = (),
    band: tuple[float, float] = ORIGINAL_BAND,
) -> Callable[[JobFeatures], float]:
    weights = {f: w for f, w in ORIGINAL_WEIGHTS.items() if f not in left_out}

    def score(item: JobFeatures) -> float:
        values = original_values(item, profile)
        values["semantic"] = rescale(item.similarity, band)
        return sum(contributions(values, weights, typical={}).values())  # unknown = 0.5

    return score


def open_lists(scored: Scored) -> dict[str, list[int]]:
    """For candidates who state no place, remote wish or pay, like the original's test profiles.
    What was it in the original formula that lost to plain similarity?"""
    profile = scored.candidate.profile
    return {
        "vector": _rank(scored, similarity, None),
        "original formula": _rank(scored, _original(profile), 2),
        "original, no cap": _rank(scored, _original(profile), None),
        "original, wider band": _rank(scored, _original(profile, band=PROFILE_BAND), 2),
        "original, no freshness": _rank(scored, _original(profile, ("freshness",)), 2),
        "original, no seniority": _rank(scored, _original(profile, ("seniority",)), 2),
        "original, no skills": _rank(scored, _original(profile, ("required_skills",)), 2),
        "weighted": _rank(scored, _weighted(DEFAULT_WEIGHTS), 2),
    }


def original_procedure(scored: Scored, role: dict[int, int]) -> dict[str, list[int]]:
    """How the original was measured: the simulated saves and dismissals came from the tested
    system's own list, and were then removed from every list."""
    own = _rank(scored, _original(scored.candidate.profile), 2)
    good = [j for j in own if role.get(j) == 2][:FEEDBACK_EACH]
    removed = {*good, *[j for j in own if role.get(j) == 0][:FEEDBACK_EACH]}
    return {
        "vector": _rank(scored, similarity, None, without=removed),
        "original formula": _rank(scored, _original(scored.candidate.profile), 2, without=removed),
    }


def _weighted(weights: dict[str, float]) -> Callable[[JobFeatures], float]:
    return lambda item: sum(contributions(item.values, weights).values())


def cold_lists(scored: Scored) -> dict[str, list[int]]:
    """Top 10 of every system without decisions. All rank the same candidates."""
    profile = scored.candidate.profile
    ours = _weighted(DEFAULT_WEIGHTS)

    original = _original(profile)

    lists = {
        "vector": _rank(scored, similarity, None),
        "vector, company cap": _rank(scored, similarity, 2),
        "original formula": _rank(scored, original, 2),
        "original formula, no cap": _rank(scored, original, None),
        "weighted": _rank(scored, ours, 2),
        "weighted, no cap": _rank(scored, ours, None),
    }
    for name, left_out in ABLATIONS.items():
        kept = {f: w for f, w in DEFAULT_WEIGHTS.items() if f not in left_out}
        lists[f"weighted, {name}"] = _rank(scored, _weighted(kept), 2)
    return lists


class MissingJudgements(SystemExit):
    """A compared system now ranks jobs nobody judged (the data changed since labelling)."""

    def __init__(self, todo: dict[str, list[str]]) -> None:
        super().__init__(f"judgements are missing: { {n: len(v) for n, v in todo.items()} }")
        self.todo = todo


def grades(labels: dict[str, list[Any]], ids: dict[str, int], kind: str) -> dict[int, int]:
    result = {}
    for key, (role, place, level) in labels.items():
        if key not in ids:
            continue
        fit = 0 if place == "bad" else max(0, role - (level == "off"))
        result[ids[key]] = role if kind == "role" else fit
    return result


def choose_feedback(name: str, fit: dict[int, int]) -> tuple[list[int], list[int]]:
    """Three good and three bad jobs, at random from what all systems showed. Taking them from the
    weighted ranking's own list (as the original did) would remove that system's best jobs."""
    order = sorted(fit)
    random.Random(name).shuffle(order)
    good = [j for j in order if fit[j] == 2][:FEEDBACK_EACH]
    return good, [j for j in order if fit[j] == 0][:FEEDBACK_EACH]


def _metrics(ids: list[int], role: dict[int, int], fit: dict[int, int]) -> dict[str, Any]:
    return {
        "ndcg_fit": ndcg_at_k(ids, fit, K),
        "ndcg_role": ndcg_at_k(ids, role, K),
        "precision_fit": precision_at_k(ids, fit, K, min_grade=2),
        "recall_fit": recall_at_k(ids, fit, K, min_grade=2),
        "unjudged": sum(j not in fit for j in ids),
    }


def run(session: Session, pool_file: Path | None) -> dict[str, Any] | None:
    embedder = make_embedder(get_settings())
    profiles = json.loads(PROFILES.read_text())["profiles"]
    labels = json.loads(LABELS.read_text())["labels"] if LABELS.exists() else {}
    reserved = [tuple(k.split(":", 1)) for k in json.loads(HOLDOUT.read_text())["postings"]]
    keys = {
        job_id: f"{source}:{external}"
        for job_id, source, external in session.execute(
            select(Job.id, Source.name, Job.external_id).join(Source)
        )
    }
    ids = {key: job_id for job_id, key in keys.items()}
    holdout = select(Job.id).join(Source).where(tuple_(Source.name, Job.external_id).in_(reserved))
    conditions = [Job.id.not_in(holdout)]

    todo: dict[str, list[str]] = {}
    rows, masking, clipped = [], [], []
    shown: dict[str, list[list[int]]] = {}
    latency: dict[str, list[float]] = {"vector": [], "weighted": [], "personalised": []}
    for name, data in profiles.items():
        user = User(email=f"{name}@eval.invalid")
        session.add(user)
        session.flush()
        save_profile(session, user.id, CandidateProfile.model_validate(data), embedder)

        def ranked(user_id: int = user.id, **options: Any) -> Scored:
            return rank_jobs(session, user_id, embedder, conditions=conditions, **options)

        scored = ranked(personalised=False)
        lists = cold_lists(scored)
        anyone = User(email=f"{name}-open@eval.invalid")
        session.add(anyone)
        session.flush()
        without = {k: v for k, v in data.items() if k not in PREFERENCES}
        save_profile(session, anyone.id, CandidateProfile.model_validate(without), embedder)
        scored_open = ranked(user_id=anyone.id)
        opened = open_lists(scored_open)
        judged = labels.get(name, {})
        role, fit = grades(judged, ids, "role"), grades(judged, ids, "fit")
        shown_now = [*lists.values(), *opened.values()]
        if all(j in role for found in opened.values() for j in found):
            biased = original_procedure(scored_open, role)
            shown_now += biased.values()
        missing = {j for found in shown_now for j in found} - role.keys()
        cold = {j for found in lists.values() for j in found}
        good, bad = choose_feedback(name, {j: g for j, g in fit.items() if j in cold})
        if not missing:
            for job_id in good:
                record(session, user.id, job_id, "save")
            for job_id in bad:
                record(session, user.id, job_id, "dismiss")
            after = {
                "vector": ranked(ranking="vector", company_cap=None).job_ids,
                "weighted": ranked(personalised=False).job_ids,
                "personalised": ranked().job_ids,
            }
            missing = {j for found in after.values() for j in found} - role.keys()
        if missing:
            order = sorted(missing)
            random.Random(name).shuffle(order)  # hides which system found a job, and where
            todo[name] = [keys[j] for j in order]
            continue

        timed: dict[str, dict[str, Any]] = {
            "vector": {"ranking": "vector", "company_cap": None},
            "weighted": {"personalised": False},
            "personalised": {},
        }
        for _ in range(5):
            for system, options in timed.items():
                started = time.perf_counter()
                ranked(**options)
                latency[system].append((time.perf_counter() - started) * 1000)

        seen = {*good, *bad}
        role_left = {j: g for j, g in role.items() if j not in seen}
        fit_left = {j: g for j, g in fit.items() if j not in seen}
        rows.append(
            {
                "profile": name,
                "good_jobs": sum(g == 2 for g in fit.values()),
                "saved": len(good),
                "dismissed": len(bad),
                "open": {s: _metrics(found, role, fit) for s, found in opened.items()},
                "biased": {s: _metrics(found, role, fit) for s, found in biased.items()},
                "cold": {s: _metrics(found, role, fit) for s, found in lists.items()},
                "after": {s: _metrics(found, role_left, fit_left) for s, found in after.items()},
                "factors": ranked().weights.factors,
            }
        )
        for system, found in lists.items():
            shown.setdefault(system, []).append(found)
        for system, found in after.items():
            shown.setdefault(f"{system} (after)", []).append(found)
        masking += _masking(scored, name)
        clipped.append(_clipped(ranked()))

    if pool_file:
        pool_file.write_text(json.dumps(todo, indent=1))
        print({name: len(found) for name, found in todo.items()})
        return None
    if todo:
        raise MissingJudgements(todo)
    return _report(session, rows, shown, masking, clipped, latency, labels)


def _masking(scored: Scored, name: str) -> list[dict[str, Any]]:
    """Where would a job rank if its skills hadn't been extracted? Same job, same profile,
    so any change comes from the skill data alone."""
    with_skills = _rank(scored, _weighted(DEFAULT_WEIGHTS), None, limit=10**6)
    rows = []
    for job_id in with_skills:
        item = scored.features[job_id]
        share = item.values["required_skills"]
        if share is None:
            continue
        hidden = {**item.values, "required_skills": None, "preferred_skills": None}
        mine = sum(contributions(hidden, DEFAULT_WEIGHTS).values())
        others = (scored.features[j] for j in with_skills if j != job_id)
        rank = 1 + sum(_weighted(DEFAULT_WEIGHTS)(o) > mine for o in others)
        rows.append(
            {
                "profile": name,
                "job_id": job_id,
                "share": share,
                "rank": with_skills.index(job_id) + 1,
                "rank_if_unknown": rank,
            }
        )
    return rows


def _clipped(scored: Scored) -> dict[str, float | None]:
    """Share of the 30 best candidates whose similarity is at the top of the scale."""

    def share(values: list[float], band: tuple[float, float]) -> float | None:
        best = sorted(values, reverse=True)[:30]
        return sum(v >= band[1] for v in best) / len(best) if best else None

    pool = [scored.features[j] for j in scored.found_by if j in scored.features]
    low, high = SAVED_BAND
    saved = [low + a * (high - low) for i in pool if (a := i.values.get("affinity")) is not None]
    similarity = [item.similarity for item in pool if item.similarity is not None]
    return {
        "profile_original": share(similarity, ORIGINAL_BAND),
        "profile_now": share(similarity, PROFILE_BAND),
        "saved_original": share(saved, ORIGINAL_BAND),
        "saved_now": share(saved, SAVED_BAND),
    }


def _list_quality(session: Session, lists: list[list[int]]) -> dict[str, float]:
    ids = {j for found in lists for j in found}
    company = dict(
        (job_id, company_id)
        for job_id, company_id in session.execute(
            select(Job.id, Job.company_id).where(Job.id.in_(ids))
        )
    )
    vectors = {
        job_id: np.asarray(vector, dtype=float)
        for job_id, vector in session.execute(
            select(JobEmbedding.job_id, JobEmbedding.embedding).where(JobEmbedding.job_id.in_(ids))
        )
    }
    return {
        # Different jobs shown over all candidates: 1.0 = nobody gets the same job.
        "coverage": len(ids) / sum(map(len, lists)),
        "companies": fmean(len({company[j] or -j for j in found}) for found in lists),
        "similarity_within": fmean(
            fmean(float(vectors[a] @ vectors[b]) for a, b in combinations(found, 2))
            for found in lists
        ),
    }


def _difference(rows: list[dict[str, Any]], part: str, a: str, b: str, metric: str) -> list[float]:
    pairs = [(r[part][a][metric], r[part][b][metric]) for r in rows]
    scorable = [(x, y) for x, y in pairs if x is not None and y is not None]
    return list(
        paired_bootstrap([x for x, _ in scorable], [y for _, y in scorable], seed=BOOTSTRAP_SEED)
    )


def _report(
    session: Session,
    rows: list[dict[str, Any]],
    shown: dict[str, list[list[int]]],
    masking: list[dict[str, Any]],
    clipped: list[dict[str, float | None]],
    latency: dict[str, list[float]],
    labels: dict[str, Any],
) -> dict[str, Any]:
    def summary(part: str) -> dict[str, Any]:
        suffix = " (after)" if part == "after" else ""
        return {
            system: {
                **{m: mean([r[part][system][m] for r in rows]) for m in rows[0][part][system]},
                **_list_quality(session, shown[system + suffix]),
            }
            for system in rows[0][part]
        }

    cold = rows[0]["cold"]
    compare = [("cold", system, "vector") for system in cold if system != "vector"]
    compare += [("cold", s, "weighted") for s in cold if s.startswith("weighted,")]
    compare += [("after", "personalised", "weighted"), ("after", "personalised", "vector")]
    compare += [("after", "weighted", "vector")]
    opened, biased_systems = rows[0]["open"], rows[0]["biased"]
    compare += [("biased", "original formula", "vector")]
    compare += [("open", system, "vector") for system in opened if system != "vector"]
    compare += [("open", s, "original formula") for s in opened if s.startswith("original,")]
    moves = [m["rank_if_unknown"] - m["rank"] for m in masking]
    return results.stamp(
        "recommendations",
        dataset=results.dataset_version(session),
        vocabulary=vocabulary_version(),
        model=get_settings().embedding_model,
        weights=DEFAULT_WEIGHTS,
        labelled_by="AI assistant, not checked by a person",
        judged=sum(map(len, labels.values())),
        active_jobs=session.scalar(select(func.count()).where(Job.status == "active")),
        jobs_with_skills=session.scalar(select(func.count(func.distinct(JobSkill.job_id)))),
        open={s: mean([r["open"][s]["ndcg_role"] for r in rows]) for s in opened},
        biased={s: mean([r["biased"][s]["ndcg_role"] for r in rows]) for s in biased_systems},
        cold=summary("cold"),
        after=summary("after"),
        differences=[
            {"when": w, "a": a, "b": b, **{m: _difference(rows, w, a, b, m) for m in
             ("ndcg_fit", "ndcg_role")}}
            for w, a, b in compare
        ],
        latency_ms={
            s: {"median": median(v), "p95": sorted(v)[int(0.95 * len(v))]}
            for s, v in latency.items()
        },
        clipped={key: mean([c[key] for c in clipped]) for key in clipped[0]},
        masking={"jobs": len(masking), "better": sum(m > 0 for m in moves),
                 "worse": sum(m < 0 for m in moves), "same": sum(m == 0 for m in moves),
                 "rows": masking},
        profiles=rows,
    )  # fmt: skip


def to_markdown(report: dict[str, Any]) -> str:
    fmt = results.fmt

    def systems(part: dict[str, Any]) -> list[str]:
        columns = ["ndcg_fit", "ndcg_role", "precision_fit", "recall_fit", "unjudged", "coverage",
                   "companies", "similarity_within"]  # fmt: skip
        return results.table(
            ["System", "NDCG@10 fit", "NDCG@10 role", "P@10 fit", "R@10 fit", "Unjudged",
             "Coverage", "Companies in 10", "Similarity within a list"],
            [[name, *(fmt(values[c], 1 if c in ("unjudged", "companies") else 3) for c in columns)]
             for name, values in part.items()],
        )  # fmt: skip

    def interval(values: list[float]) -> str:
        return f"{values[0]:+.3f} [{values[1]:+.3f}, {values[2]:+.3f}]"

    masking = report["masking"]
    lines = [
        f"# Recommendation eval: {report['generated_at']}",
        "",
        f"Commit `{report['commit']}`, dataset `{report['dataset']}`, vocabulary "
        f"`{report['vocabulary']}`, model `{report['model']}`. {len(report['profiles'])} invented "
        f"candidates, {report['judged']} judged pairs, {report['active_jobs']} active jobs, "
        f"{report['jobs_with_skills']} of them with skills.",
        "",
        "**Preliminary.** The labels are by an AI assistant and not checked by a person. The place "
        "and level labels describe things the weighted ranking also uses, so `fit` favours it.",
        "",
        "## Without decisions",
        "",
        *systems(report["cold"]),
        "",
        f"## After {FEEDBACK_EACH} saved and {FEEDBACK_EACH} dismissed jobs",
        "",
        "Those six jobs are removed from the lists and from the ideal order.",
        "",
        *systems(report["after"]),
        "",
        "## Candidates without any stated preference",
        "",
        "The original project's test: no place, no remote wish, no pay, judged on the kind of work "
        "only.",
        "",
        *results.table(
            ["System", "NDCG@10 role"], [[s, fmt(v)] for s, v in report["open"].items()]
        ),
        "",
        "The same two, measured like the original did: up to three good and three bad jobs are "
        "taken from the list of the original formula, then removed from both lists but not from "
        "the ideal order.",
        "",
        *results.table(
            ["System", "NDCG@10 role"], [[s, fmt(v)] for s, v in report["biased"].items()]
        ),
        "",
        "## Differences in NDCG@10 (95% bootstrap interval over candidates)",
        "",
        *results.table(
            ["When", "Comparison", "fit", "role"],
            [
                [d["when"], f"{d['a']} − {d['b']}", interval(d["ndcg_fit"]),
                 interval(d["ndcg_role"])]
                for d in report["differences"]
            ],
        ),
        "",
        "## Per candidate (NDCG@10 fit)",
        "",
        *results.table(
            ["Candidate", "Good jobs", "vector", "original formula", "weighted",
             "after: weighted", "after: personalised"],
            [
                [r["profile"], r["good_jobs"],
                 *(fmt(r["cold"][s]["ndcg_fit"]) for s in ("vector", "original formula",
                                                          "weighted")),
                 *(fmt(r["after"][s]["ndcg_fit"]) for s in ("weighted", "personalised"))]
                for r in report["profiles"]
            ],
        ),
        "",
        "## Time (ms, without loading the model)",
        "",
        *results.table(
            ["System", "Median", "p95"],
            [[s, fmt(v["median"], 0), fmt(v["p95"], 0)] for s, v in report["latency_ms"].items()],
        ),
        "",
        "## Similarities at the top of their scale (share of the 30 best candidates)",
        "",
        *results.table(
            ["Compared with", "Original band", "Band now"],
            [[what, fmt(report["clipped"][f"{key}_original"]), fmt(report["clipped"][f"{key}_now"])]
             for what, key in (("the profile", "profile"), ("saved jobs", "saved"))],
        ),
        "",
        "## What knowing a job's skills changes",
        "",
        f"{masking['jobs']} pairs with known required skills, each ranked again as if they were "
        f"unknown. Knowing them moved {masking['better']} up, {masking['worse']} down and left "
        f"{masking['same']}.",
    ]  # fmt: skip
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pool", type=Path, help="write the jobs that still need a judgement")
    args = parser.parse_args()
    with Session(get_engine()) as session:
        report = run(session, args.pool)
        if report:
            stem = results.save(report, to_markdown(report))
            print(to_markdown(report), f"\nsaved {stem}.json and .md")
        session.rollback()


if __name__ == "__main__":
    main()
