"""Stage 2: a weighted sum, adjusted to the user's own decisions, and the company limit.

  score = Σ weight × value        weights sum to 1, values are 0..1

This is a formula with weights that a person chose. Nothing is trained: the adjustment in
`personalise` is also a fixed rule, applied to one user's clicks. It is not machine learning.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from statistics import fmean

from jobmatch_ai.recommendations.features import Values

# What an unknown value counts as. In general the middle: a posting that says nothing ranks below
# one known to fit and above one known not to.
NEUTRAL = 0.5
# Skills are different: they are mostly unknown because we haven't read the posting yet, and the
# typical known value is low. With 0.5, having its skills read pushed a job down in 104 of 122
# cases. So unknown counts as typical: the average over the 200 nearest jobs of ten test
# profiles was 0.17 and 0.05 (0.23 and 0.06 over the nearest 50).
TYPICAL = {"required_skills": 0.2, "preferred_skills": 0.05}

MIN_DECISIONS = 3  # with fewer, the weights stay as they are
LEARNING_RATE = 2.0  # how strongly a difference between liked and dismissed jobs counts
SHRINKAGE = 10  # n decisions are trusted n / (n + 10): 3 -> 23%, 30 -> 75%
MAX_FACTOR = 3.0  # a weight changes at most threefold
AFFINITY_WEIGHT = 0.15  # the share for "similar to jobs you saved"


@dataclass
class Weights:
    values: dict[str, float]
    personalised: bool = False
    factors: dict[str, float] = field(default_factory=dict)  # how much each weight changed


def contributions(
    values: Values, weights: dict[str, float], typical: dict[str, float] = TYPICAL
) -> dict[str, float]:
    """Each feature's share of the score. The score is their sum."""
    result = {}
    for name, weight in weights.items():
        value = values.get(name)
        result[name] = weight * (typical.get(name, NEUTRAL) if value is None else value)
    return result


def personalise(
    base: dict[str, float],
    liked: Sequence[Values],
    dismissed: Sequence[Values],
    pool: Sequence[Values],
    *,
    has_affinity: bool,
) -> Weights:
    """Give more weight to what separates this user's liked jobs from the dismissed ones.

      gap    = average over liked jobs - average over dismissed jobs
      factor = exp(2 × n / (n + 10) × gap), kept within 1/3 and 3

    n counts the decisions on jobs where the value is known. Unknown values are left out:
    otherwise the weights would learn which postings happened to be complete. If the
    user hasn't dismissed (or liked) anything, the candidate pool stands in for that side.
    """
    if len(liked) + len(dismissed) < MIN_DECISIONS:
        return Weights(dict(base))
    factors = {}
    for name in base:
        up, down, average = (_known(side, name) for side in (liked, dismissed, pool))
        n = len(up) + len(down)
        up = up if liked else average
        down = down if dismissed else average
        gap = fmean(up) - fmean(down) if up and down else 0.0
        factor = math.exp(LEARNING_RATE * n / (n + SHRINKAGE) * gap)
        factors[name] = min(MAX_FACTOR, max(1 / MAX_FACTOR, factor))

    share = 1 - AFFINITY_WEIGHT if has_affinity else 1.0
    total = sum(base[name] * factors[name] for name in base)
    values = {name: share * base[name] * factors[name] / total for name in base}
    if has_affinity:
        values["affinity"] = AFFINITY_WEIGHT
    return Weights(values, personalised=True, factors=factors)


def _known(rows: Sequence[Values], name: str) -> list[float]:
    return [value for row in rows if (value := row.get(name)) is not None]


def cap_per_company(
    ranked: Sequence[int], company_of: dict[int, int | None], cap: int, limit: int
) -> list[int]:
    """At most `cap` jobs per company. If that leaves free places, the skipped jobs fill them:
    a third job from one company is better than an empty place. Unknown companies aren't capped."""
    picked: list[int] = []
    skipped: list[int] = []
    count: dict[int, int] = {}
    for job_id in ranked:
        if len(picked) == limit:
            break
        company = company_of[job_id]
        if company is not None and count.get(company, 0) >= cap:
            skipped.append(job_id)
            continue
        if company is not None:
            count[company] = count.get(company, 0) + 1
        picked.append(job_id)
    return picked + skipped[: limit - len(picked)]
