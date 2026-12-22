"""Ranking metrics, written out by hand so each line can be explained.

All functions take:
  ranked    the ids a system returned, best first
  grades    id -> relevance grade (0 = not relevant, 1 = related, 2 = clearly right).
            An id missing from `grades` counts as 0 (see "pooling" in docs/search.md).

Definitions (k = cut-off, usually 10):
  recall@k   share of ALL relevant jobs that appear in the top k
  MRR        1 / rank of the first relevant result (0 if none), averaged over queries
  NDCG@k     rewards putting highly graded jobs early; 1.0 = the best possible order.
             DCG = sum(gain_i / log2(i + 1)) with gain = 2^grade - 1,
             NDCG = DCG / DCG of the ideal order.
Reference: Järvelin & Kekäläinen (2002), the standard NDCG definition.

How edge cases are handled (docs/evals.md has the full table):
  duplicates      a repeated id counts once, at its first position
  zero relevant   recall, MRR and NDCG return None (the query can't be scored; `mean` skips it);
                  precision returns 0.0, because returning nothing relevant is a real outcome
  unjudged        counted as 0 by default; `unjudged_at_k` says how often that happened, and
                  `ndcg_at_k(..., judged_only=True)` drops unjudged ids first ("condensed list")
  excluded        `exclude` removes ids (e.g. jobs the user already saved) from the ranking AND
                  from the ideal order, so a system isn't punished for hiding them
"""

import math
from collections.abc import Collection, Mapping, Sequence
from typing import Any


def relevant_ids(grades: Mapping[int, int], min_grade: int = 1) -> set[int]:
    return {item for item, grade in grades.items() if grade >= min_grade}


def _unique(ranked: Sequence[int]) -> list[int]:
    return list(dict.fromkeys(ranked))


def recall_at_k(
    ranked: Sequence[int], grades: Mapping[int, int], k: int, min_grade: int = 1
) -> float | None:
    """None when the query has no relevant job at all (it can't be scored)."""
    relevant = relevant_ids(grades, min_grade)
    if not relevant:
        return None
    return len(relevant & set(_unique(ranked)[:k])) / len(relevant)


def reciprocal_rank(
    ranked: Sequence[int], grades: Mapping[int, int], min_grade: int = 1
) -> float | None:
    relevant = relevant_ids(grades, min_grade)
    if not relevant:
        return None
    for position, item in enumerate(_unique(ranked), start=1):
        if item in relevant:
            return 1 / position
    return 0.0


def _dcg(gains: Sequence[int]) -> float:
    return sum(
        ((1 << grade) - 1) / math.log2(position + 1) for position, grade in enumerate(gains, 1)
    )


def ndcg_at_k(
    ranked: Sequence[int],
    grades: Mapping[int, int],
    k: int,
    *,
    exclude: Collection[int] = (),
    judged_only: bool = False,
) -> float | None:
    grades = {item: grade for item, grade in grades.items() if item not in exclude}
    ranked = [item for item in _unique(ranked) if item not in exclude]
    if judged_only:
        ranked = [item for item in ranked if item in grades]
    ideal = sorted(grades.values(), reverse=True)[:k]
    best = _dcg(ideal)
    if best == 0:
        return None
    return _dcg([grades.get(item, 0) for item in ranked[:k]]) / best


def precision_at_k(
    ranked: Sequence[int], grades: Mapping[int, int], k: int, min_grade: int = 1
) -> float:
    """Share of the top k that is relevant. Dividing by k (not len) punishes short lists."""
    relevant = relevant_ids(grades, min_grade)
    return len([item for item in _unique(ranked)[:k] if item in relevant]) / k


def unjudged_at_k(ranked: Sequence[int], grades: Mapping[int, int], k: int) -> float | None:
    """Share of the top k that has no label at all. High values make every score unreliable."""
    top = _unique(ranked)[:k]
    return sum(item not in grades for item in top) / len(top) if top else None


# --- Lists over many users or queries -------------------------------------------------------


def distinct_share(lists: Sequence[Sequence[int]]) -> float | None:
    """Different items shown / items shown. 1.0 = no two lists share an item."""
    shown = sum(len(_unique(found)) for found in lists)
    return len({item for found in lists for item in found}) / shown if shown else None


def catalogue_coverage(lists: Sequence[Sequence[int]], catalogue_size: int) -> float | None:
    """Share of the whole catalogue that appears in at least one list."""
    if catalogue_size <= 0:
        return None
    return len({item for found in lists for item in found}) / catalogue_size


def distinct_groups(found: Sequence[int], group_of: Mapping[int, int | None]) -> int:
    """Different groups (e.g. companies) in one list; an item without a group is its own."""
    return len({group_of.get(item) or -item for item in _unique(found)})


# --- Extraction ---------------------------------------------------------------------------


def set_scores(
    found: Collection[Any], expected: Collection[Any]
) -> tuple[float | None, float | None, float | None]:
    """Precision, recall and F1 of a predicted set against the labelled set.
    Precision is None when nothing was predicted, recall when nothing was expected; F1 is None
    if either is None (both empty: nothing to score, not a perfect score)."""
    right = len(set(found) & set(expected))
    precision = right / len(set(found)) if found else None
    recall = right / len(set(expected)) if expected else None
    return precision, recall, f1(precision, recall)


def f1(precision: float | None, recall: float | None) -> float | None:
    if precision is None or recall is None:
        return None
    return 2 * precision * recall / (precision + recall) if precision + recall else 0.0


def field_rates(verdicts: Mapping[str, int]) -> dict[str, float | None]:
    """From counts of right / wrong / missed / invented over judged fields (skipped fields
    aren't counted): accuracy, missing rate (stated but not found) and unsupported rate
    (filled in although the label says the posting doesn't state it)."""
    total = sum(verdicts.get(v, 0) for v in ("right", "wrong", "missed", "invented"))
    if not total:
        return {"accuracy": None, "missing_rate": None, "unsupported_rate": None}
    return {
        "accuracy": verdicts.get("right", 0) / total,
        "missing_rate": verdicts.get("missed", 0) / total,
        "unsupported_rate": verdicts.get("invented", 0) / total,
    }


# --- Agent scenarios ----------------------------------------------------------------------


def rate(rows: Sequence[Mapping[str, Any]], check: str) -> float | None:
    """Share of rows where `check` is True; rows where it is None (not applicable) are skipped."""
    values = [row[check] for row in rows if row.get(check) is not None]
    return sum(map(bool, values)) / len(values) if values else None


# --- Operational --------------------------------------------------------------------------


def percentile(values: Sequence[float], q: float) -> float | None:
    """Nearest-rank percentile: the smallest value with at least q% of values at or below it.
    No interpolation, so it is always a value that was measured."""
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(q / 100 * len(ordered)) - 1)]


def latency_summary(values: Sequence[float]) -> dict[str, float | int | None]:
    """Median and 95th percentile of timings, with how many were measured."""
    return {"median": percentile(values, 50), "p95": percentile(values, 95), "calls": len(values)}


def mean(values: Sequence[float | None]) -> float | None:
    """Average of the scorable queries (None entries are skipped)."""
    present = [value for value in values if value is not None]
    return sum(present) / len(present) if present else None


def paired_bootstrap(
    a: Sequence[float], b: Sequence[float], rounds: int = 10_000, seed: int = 0
) -> tuple[float, float, float]:
    """Mean difference (a - b) over queries, with a 95% bootstrap interval.

    With only ~30 queries, a gap of 0.01 between two systems is noise. This
    resamples the queries (with replacement) `rounds` times and recomputes
    the mean difference each time; the 2.5th and 97.5th percentiles bound it.
    If the interval contains 0, the data cannot tell the systems apart.
    The seed is fixed so the same inputs give the same interval.
    """
    import random

    rng = random.Random(seed)
    diffs = [x - y for x, y in zip(a, b, strict=True)]
    n = len(diffs)
    means = sorted(sum(rng.choices(diffs, k=n)) / n for _ in range(rounds))
    return sum(diffs) / n, means[int(0.025 * rounds)], means[int(0.975 * rounds) - 1]


# --- Agreement between two annotators -------------------------------------------------------


def cohen_kappa(a: Sequence[Any], b: Sequence[Any]) -> float | None:
    """Agreement beyond chance between two annotators who labelled the same items:
    kappa = (observed - expected) / (1 - expected), where expected is the agreement two
    annotators with these label frequencies would reach by chance. 1 = perfect, 0 = chance.
    None when fewer than two items, or when both always gave one same label (undefined)."""
    if len(a) != len(b):
        raise ValueError("both annotators must label the same items")
    n = len(a)
    if n < 2:
        return None
    observed = sum(x == y for x, y in zip(a, b, strict=True)) / n
    labels = set(a) | set(b)
    expected = sum((list(a).count(c) / n) * (list(b).count(c) / n) for c in labels)
    return None if expected == 1 else (observed - expected) / (1 - expected)
