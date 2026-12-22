"""The metrics are checked against small cases worked out by hand."""

import math

import pytest

from jobmatch_ai.evals import metrics
from jobmatch_ai.evals.metrics import (
    mean,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)

GRADES = {1: 2, 2: 1, 3: 0, 4: 2}  # relevant: 1, 2, 4


def test_recall_counts_relevant_found_in_top_k() -> None:
    assert recall_at_k([1, 3, 2], GRADES, k=2) == 1 / 3  # only job 1 of {1, 2, 4}
    assert recall_at_k([1, 3, 2], GRADES, k=3) == 2 / 3
    assert recall_at_k([9, 8], GRADES, k=2) == 0.0


def test_recall_min_grade_two_counts_only_clear_matches() -> None:
    assert recall_at_k([2, 1], GRADES, k=1, min_grade=2) == 0.0  # job 2 is only grade 1
    assert recall_at_k([1, 4], GRADES, k=2, min_grade=2) == 1.0


def test_query_without_relevant_jobs_is_not_scored() -> None:
    assert recall_at_k([1], {1: 0}, k=5) is None
    assert reciprocal_rank([1], {1: 0}) is None
    assert ndcg_at_k([1], {1: 0}, k=5) is None


def test_reciprocal_rank() -> None:
    assert reciprocal_rank([3, 9, 2], GRADES) == 1 / 3
    assert reciprocal_rank([1], GRADES) == 1.0
    assert reciprocal_rank([9], GRADES) == 0.0


def test_ndcg_is_one_for_the_ideal_order_and_lower_otherwise() -> None:
    assert ndcg_at_k([1, 4, 2, 3], GRADES, k=4) == 1.0
    worse = ndcg_at_k([3, 2, 4, 1], GRADES, k=4)
    assert worse is not None and 0 < worse < 1


def test_ndcg_matches_a_hand_computed_value() -> None:
    # Ranked [2, 1]: gains 2^1-1=1 and 2^2-1=3.  DCG = 1/log2(2) + 3/log2(3).
    # Ideal [2, 1, 1...] for k=2 is grades 2,2: 3/1 + 3/log2(3).
    dcg = 1 / 1 + 3 / math.log2(3)
    ideal = 3 / 1 + 3 / math.log2(3)
    assert math.isclose(ndcg_at_k([2, 1], GRADES, k=2) or 0, dcg / ideal)


def test_precision_divides_by_k_even_for_short_lists() -> None:
    assert precision_at_k([1], GRADES, k=4) == 0.25


def test_mean_skips_unscorable_queries() -> None:
    assert mean([1.0, None, 0.0]) == 0.5
    assert mean([None]) is None


def test_bootstrap_interval_excludes_zero_for_a_consistent_gain() -> None:
    from jobmatch_ai.evals.metrics import paired_bootstrap

    better = [0.9, 0.8, 0.85, 0.9, 0.95, 0.8]
    worse = [0.5, 0.4, 0.45, 0.5, 0.55, 0.4]
    diff, low, high = paired_bootstrap(better, worse, rounds=2000)
    assert math.isclose(diff, 0.4) and low > 0 and high >= diff


def test_bootstrap_interval_contains_zero_for_noise() -> None:
    from jobmatch_ai.evals.metrics import paired_bootstrap

    a = [0.9, 0.5, 0.7, 0.6, 0.8, 0.4]
    b = [0.5, 0.9, 0.6, 0.7, 0.4, 0.8]  # same values shuffled: no real difference
    _, low, high = paired_bootstrap(a, b, rounds=2000)
    assert low < 0 < high


# --- Phase 7A: edge cases and the new utilities, each worked out by hand ----------------------


def test_a_duplicate_counts_once() -> None:
    grades = {1: 2, 2: 2}
    # Without de-duplication the top 2 would be [1, 1] and recall 0.5.
    assert metrics.recall_at_k([1, 1, 2], grades, k=2) == 1.0
    assert metrics.precision_at_k([1, 1, 2], grades, k=2, min_grade=2) == 1.0
    assert metrics.reciprocal_rank([5, 5, 1], grades) == 0.5


def test_excluded_jobs_leave_the_ranking_and_the_ideal_order() -> None:
    """Jobs the user already saved: hidden by the system, so not counted against it."""
    grades = {1: 2, 2: 1, 3: 2}
    # Left: ranking [2, 3] with grades {2: 1, 3: 2}.
    # DCG = (2^1-1)/log2(2) + (2^2-1)/log2(3) = 1 + 1.89279 = 2.89279
    # ideal [2, 1]: 3/1 + 1/log2(3) = 3.63093  ->  NDCG = 0.79671
    assert metrics.ndcg_at_k([1, 2, 3], grades, 10, exclude={1}) == pytest.approx(0.79671, abs=1e-5)
    # Excluding from the ranking only (the original project's error) gives a lower score:
    ideal_with_saved = metrics._dcg([2, 2, 1])
    assert metrics._dcg([1, 2]) / ideal_with_saved < 0.79671


def test_unjudged_results_count_as_zero_unless_the_list_is_condensed() -> None:
    grades = {1: 2}
    # [9, 1]: 9 is unjudged. DCG = 3/log2(3) = 1.89279; ideal 3 -> 0.63093
    assert metrics.ndcg_at_k([9, 1], grades, 10) == pytest.approx(0.63093, abs=1e-5)
    assert metrics.ndcg_at_k([9, 1], grades, 10, judged_only=True) == 1.0
    assert metrics.unjudged_at_k([9, 1, 8, 1], grades, 10) == pytest.approx(2 / 3)
    assert metrics.unjudged_at_k([], grades, 10) is None


def test_zero_relevant_items() -> None:
    grades = {1: 0, 2: 0}
    assert metrics.ndcg_at_k([1, 2], grades, 10) is None
    assert metrics.recall_at_k([1, 2], grades, 10) is None
    assert metrics.reciprocal_rank([1, 2], grades) is None
    assert metrics.precision_at_k([1, 2], grades, 10) == 0.0


def test_lists_coverage_and_groups() -> None:
    lists = [[1, 2, 3], [3, 4, 5]]
    assert metrics.distinct_share(lists) == pytest.approx(5 / 6)
    assert metrics.catalogue_coverage(lists, catalogue_size=10) == 0.5
    assert metrics.catalogue_coverage(lists, 0) is None
    assert metrics.distinct_groups([1, 2, 3], {1: 7, 2: 7, 3: None}) == 2


def test_set_scores_and_their_edge_cases() -> None:
    # found {python, sql, go}, expected {python, sql, docker}: 2 right
    p, r, f = metrics.set_scores({"python", "sql", "go"}, {"python", "sql", "docker"})
    assert (p, r) == pytest.approx((2 / 3, 2 / 3)) and f == pytest.approx(2 / 3)
    assert metrics.set_scores(set(), {"python"}) == (None, 0.0, None)
    assert metrics.set_scores({"go"}, set()) == (0.0, None, None)
    assert metrics.set_scores(set(), set()) == (None, None, None)  # nothing to score
    assert metrics.f1(0.0, 0.0) == 0.0


def test_field_rates() -> None:
    rates = metrics.field_rates({"right": 6, "wrong": 1, "missed": 2, "invented": 1})
    assert rates == {"accuracy": 0.6, "missing_rate": 0.2, "unsupported_rate": 0.1}
    assert metrics.field_rates({})["accuracy"] is None


def test_rates_skip_checks_that_dont_apply() -> None:
    rows: list[dict[str, bool | None]] = [{"ok": True}, {"ok": False}, {"ok": None}, {}]
    assert metrics.rate(rows, "ok") == 0.5
    assert metrics.rate([{}], "ok") is None


def test_percentiles_are_measured_values() -> None:
    values = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100]
    assert metrics.percentile(values, 50) == 50
    assert metrics.percentile(values, 95) == 100  # nearest rank: ceil(9.5) = 10th value
    assert metrics.percentile([7], 95) == 7
    assert metrics.percentile([], 50) is None


def test_cohen_kappa_by_hand() -> None:
    # observed agreement 3/4; chance: P(1) is 1/2 for A and 1/4 for B
    # expected = 1/2 * 1/4 + 1/2 * 3/4 = 1/2  ->  kappa = (0.75 - 0.5) / 0.5 = 0.5
    assert metrics.cohen_kappa([1, 1, 0, 0], [1, 0, 0, 0]) == pytest.approx(0.5)
    assert metrics.cohen_kappa([2, 1, 0], [2, 1, 0]) == 1.0
    assert metrics.cohen_kappa([1, 1], [1, 1]) is None  # one label only: undefined
    with pytest.raises(ValueError):
        metrics.cohen_kappa([1], [1, 2])
