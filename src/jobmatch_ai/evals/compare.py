"""Compare systems on the same examples: paired differences with honest uncertainty.

A "unit" is what was sampled: a query in search, a candidate in recommendations, a posting in
extraction, a conversation for the agent. The ten jobs judged for one query aren't ten
independent observations, so intervals resample units, never single judgements.

Nothing here declares a winner. A 95% interval that excludes 0 says the data, at this sample
size and with these labels, prefer one system; with fewer than MIN_UNITS units the result is
marked as too small to read.
"""

import random
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from typing import Any

MIN_UNITS = 20  # below this, an interval from resampling is itself unreliable


def bootstrap_mean(
    values: Sequence[float], rounds: int = 10_000, seed: int = 0
) -> tuple[float, float, float]:
    """Mean with a 95% percentile-bootstrap interval, resampling the values with replacement."""
    if not values:
        raise ValueError("no values")
    rng = random.Random(seed)
    n = len(values)
    means = sorted(sum(rng.choices(values, k=n)) / n for _ in range(rounds))
    return sum(values) / n, means[int(0.025 * rounds)], means[int(0.975 * rounds) - 1]


def paired(
    a: Mapping[str, float | None],
    b: Mapping[str, float | None],
    *,
    rounds: int = 10_000,
    seed: int = 0,
) -> dict[str, Any]:
    """System A minus system B over the units both could be scored on.

    Units missing from either side, or None (e.g. a query without any relevant job), are left
    out and counted, never filled in. `relative` is the difference divided by B's mean, given
    only when B's mean is positive."""
    units = sorted(u for u in a.keys() & b.keys() if a[u] is not None and b[u] is not None)
    left_out = len(a.keys() | b.keys()) - len(units)
    if not units:
        return {"units": 0, "left_out": left_out}
    xs = [float(a[u] or 0.0) for u in units]  # None was filtered out above
    ys = [float(b[u] or 0.0) for u in units]
    diffs = [x - y for x, y in zip(xs, ys, strict=True)]
    diff, low, high = bootstrap_mean(diffs, rounds, seed)
    mean_b = sum(ys) / len(ys)
    return {
        "units": len(units),
        "left_out": left_out,
        "mean_a": sum(xs) / len(xs),
        "mean_b": mean_b,
        "difference": diff,
        "ci95": [low, high],
        "relative": diff / mean_b if mean_b > 0 else None,
        "wins_ties_losses": [
            sum(d > 0 for d in diffs),
            sum(d == 0 for d in diffs),
            sum(d < 0 for d in diffs),
        ],  # fmt: skip
        "interval_excludes_zero": low > 0 or high < 0,
        "too_few_units": len(units) < MIN_UNITS,
        "seed": seed,
        "rounds": rounds,
    }


def by_subgroup(
    a: Mapping[str, float | None],
    b: Mapping[str, float | None],
    group_of: Callable[[str], str],
    **options: Any,
) -> dict[str, dict[str, Any]]:
    """The paired comparison within each subgroup (query kind, language, profile type).
    Subgroups are small: read them as a map of where differences come from, not as results."""
    groups: dict[str, list[str]] = {}
    for unit in a.keys() | b.keys():
        groups.setdefault(group_of(unit), []).append(unit)
    return {
        name: paired({u: a.get(u) for u in units}, {u: b.get(u) for u in units}, **options)
        for name, units in sorted(groups.items())
    }


def failures(rows: Sequence[Mapping[str, Any]], category: str = "failure") -> dict[str, int]:
    """How often each failure category occurs, most common first; rows without one are skipped."""
    counts = Counter(row[category] for row in rows if row.get(category))
    return dict(counts.most_common())
