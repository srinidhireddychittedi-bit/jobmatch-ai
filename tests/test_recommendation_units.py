"""Features, weights, personalisation, the company limit and explanations, without a database."""

from datetime import timedelta
from typing import Any

import pytest
from pydantic import ValidationError

from jobmatch_ai.config import Settings
from jobmatch_ai.db.models import Job
from jobmatch_ai.profile.models import CandidateProfile
from jobmatch_ai.recommendations.explain import explain
from jobmatch_ai.recommendations.features import (
    PROFILE_BAND,
    Candidate,
    JobFeatures,
    Values,
    freshness,
    location_fit,
    rescale,
    salary_fit,
    seniority_fit,
    skill_share,
)
from jobmatch_ai.recommendations.scoring import (
    AFFINITY_WEIGHT,
    MAX_FACTOR,
    TYPICAL,
    cap_per_company,
    contributions,
    personalise,
)
from jobmatch_ai.recommendations.weights import DEFAULT_WEIGHTS
from jobmatch_ai.search.locations import place_matches
from tests.factories import NOW

# --- Features: known fit, known mismatch, unknown -------------------------------------------


def test_similarity_is_stretched_over_its_band() -> None:
    assert rescale(0.50, PROFILE_BAND) == 0.0
    assert rescale(0.675, PROFILE_BAND) == pytest.approx(0.5)
    assert rescale(0.95, PROFILE_BAND) == 1.0
    assert rescale(None, PROFILE_BAND) is None
    # The best real matches (0.75 to 0.79) must not tie, as they did in the original.
    assert rescale(0.75, PROFILE_BAND) < rescale(0.79, PROFILE_BAND) < 1  # type: ignore[operator]


def test_skill_share() -> None:
    assert skill_share({1, 2, 3, 4}, {1, 2, 9}) == 0.5
    assert skill_share({1}, set()) == 0.0  # known mismatch
    assert skill_share(set(), {1}) is None  # nothing known about the job


@pytest.mark.parametrize(
    ("job", "candidate", "expected"),
    [
        ("senior", "senior", 1.0),
        ("lead", "senior", 0.5),
        ("junior", "senior", 0.0),
        (None, "senior", None),
        ("senior", None, None),
    ],
)
def test_seniority_fit(job: str | None, candidate: str | None, expected: float | None) -> None:
    assert seniority_fit(job, candidate) == expected


def test_level_is_estimated_from_years_only_if_not_stated() -> None:
    def level(**values: Any) -> str | None:
        return Candidate(CandidateProfile(**values), set(), None).seniority

    assert [level(years_experience=y) for y in (1, 3, 7, 30)] == [
        "junior",
        "mid",
        "senior",
        "senior",  # years alone don't make someone a lead
    ]
    assert level(years_experience=30, seniority="mid") == "mid"
    assert level() is None


@pytest.mark.parametrize(
    ("remote_type", "location", "wants", "places", "expected"),
    [
        ("remote", "USA", None, [], None),  # no preference: no bonus for anybody
        ("onsite", "Paris", None, [], None),
        ("remote", "USA", "remote", ["Berlin"], 0.0),  # remote, but not from Berlin
        ("remote", "EMEA", "remote", ["Berlin"], 1.0),
        ("remote", "Germany", "remote", ["Berlin"], 1.0),
        ("remote", "Worldwide", "remote", ["Berlin"], 1.0),
        ("remote", "Remote", "remote", ["Berlin"], 1.0),
        ("remote", "Homeoffice", "remote", ["Berlin"], 1.0),
        ("remote", "Argentina", "remote", ["Berlin"], None),  # unknown place: no bonus
        ("remote", "Argentina", "remote", ["Argentina"], 1.0),
        ("remote", None, "onsite", ["Berlin"], 0.7),
        ("remote", "USA", "remote", [], 1.0),  # named no place: can't rule it out
        (None, "Berlin", None, ["Berlin, Germany"], 1.0),
        (None, "München", None, ["Munich"], 1.0),
        (None, "Hamburg", None, ["Berlin, Germany"], 0.0),  # Berlin, not all of Germany
        (None, "Berlin", "remote", ["Berlin"], 0.6),
        (None, "Delft", None, ["Netherlands"], None),  # a place we don't know
        (None, None, None, ["Berlin"], None),
        ("onsite", None, "remote", [], 0.0),
        (None, "Paris", "remote", [], None),
    ],
)
def test_location_fit(
    remote_type: str | None,
    location: str | None,
    wants: Any,
    places: list[str],
    expected: float | None,
) -> None:
    profile = CandidateProfile(locations=places, remote_preference=wants)

    assert location_fit(Job(remote_type=remote_type, location=location), profile) == expected


def test_place_matches_whole_words_only() -> None:
    assert place_matches("Austin", ["US"], remote=False) is True  # a city in the gazetteer
    assert place_matches("Belarus", ["US"], remote=False) is None


def test_salary_fit_never_compares_unknown_or_different_currencies() -> None:
    wish = CandidateProfile(salary_floor=80_000, salary_currency="EUR")

    def fit(**values: Any) -> float | None:
        return salary_fit(Job(**values), wish)

    assert fit(salary_min=60_000, salary_max=90_000, currency="EUR") == 1.0
    assert fit(salary_max=60_000, currency="EUR") == pytest.approx(0.5)
    assert fit(salary_max=30_000, currency="EUR") == 0.0
    assert fit(salary_max=90_000, currency="USD") is None
    assert fit(salary_max=90_000) is None  # the original compared these as if they were EUR
    assert fit() is None
    assert salary_fit(Job(salary_max=1, currency="EUR"), CandidateProfile()) is None


def test_freshness_halves_every_two_weeks() -> None:
    assert freshness(NOW, NOW) == 1.0
    assert freshness(NOW - timedelta(days=14), NOW) == pytest.approx(0.5)
    assert freshness(NOW + timedelta(days=3), NOW) == 1.0
    assert freshness(None, NOW) is None


# --- Scores and weights ----------------------------------------------------------------------


def values(**known: float | None) -> Values:
    return {**dict.fromkeys(DEFAULT_WEIGHTS), **known}


def score(item: Values) -> float:
    return sum(contributions(item, DEFAULT_WEIGHTS).values())


def test_worked_example_from_the_docs() -> None:
    parts = contributions(
        values(semantic=0.8, seniority=1.0, location=1.0, freshness=0.9), DEFAULT_WEIGHTS
    )

    assert parts == pytest.approx(
        {
            "semantic": 0.40,
            "required_skills": 0.03,
            "preferred_skills": 0.0025,
            "seniority": 0.10,
            "location": 0.12,
            "salary": 0.025,
            "freshness": 0.027,
        }
    )
    assert sum(parts.values()) == pytest.approx(0.7045)


def test_default_weights_sum_to_one() -> None:
    assert sum(DEFAULT_WEIGHTS.values()) == pytest.approx(1.0)


@pytest.mark.parametrize("feature", sorted(DEFAULT_WEIGHTS))
def test_unknown_ranks_between_a_fit_and_a_mismatch(feature: str) -> None:
    assert (
        score(values(**{feature: 0.0}))
        < score(values(**{feature: None}))
        < score(values(**{feature: 1.0}))
    )


def test_reading_a_jobs_skills_does_not_punish_a_typical_overlap() -> None:
    known = score(values(required_skills=TYPICAL["required_skills"]))
    assert known == pytest.approx(score(values()))


def test_weights_are_configurable_and_checked() -> None:
    def configured(weights: dict[str, float]) -> dict[str, float]:
        return Settings(_env_file=None, recommendation_weights=weights).recommendation_weights

    assert configured({"semantic": 3, "location": 1})["semantic"] == 0.75
    assert sum(configured({"semantic": 3, "location": 1}).values()) == pytest.approx(1.0)
    wrong_weights: list[dict[str, float]] = [
        {"semantics": 1.0},
        {"semantic": -1.0, "location": 3.0},
        {"semantic": 0},
        {},
    ]
    for wrong in wrong_weights:
        with pytest.raises(ValidationError):
            configured(wrong)


# --- Personalisation --------------------------------------------------------------------------


def adjust(liked: list[Values], dismissed: list[Values], **options: Any) -> Any:
    pool = options.pop("pool", [values(semantic=0.5)])
    return personalise(
        DEFAULT_WEIGHTS, liked, dismissed, pool, has_affinity=options.get("has_affinity", False)
    )


def test_too_few_decisions_change_nothing() -> None:
    weights = adjust([values(semantic=1.0)], [values(semantic=0.0)], has_affinity=True)

    assert weights.values == DEFAULT_WEIGHTS
    assert not weights.personalised


def test_worked_personalisation_example_from_the_docs() -> None:
    weights = adjust([values(location=1.0)] * 3, [values(location=0.0)] * 3)

    assert weights.factors["location"] == pytest.approx(2.117, abs=1e-3)  # exp(2 × 6/16 × 1)
    assert weights.values["location"] == pytest.approx(0.224, abs=1e-3)  # 0.12 -> 0.22
    assert weights.values["semantic"] < DEFAULT_WEIGHTS["semantic"]
    assert sum(weights.values.values()) == pytest.approx(1.0)


def test_the_opposite_taste_moves_the_weight_the_other_way() -> None:
    weights = adjust([values(location=0.0)] * 3, [values(location=1.0)] * 3)

    assert weights.factors["location"] < 1


def test_unknown_values_teach_nothing() -> None:
    """The liked jobs happen to have known skills. That says nothing about the user."""
    weights = adjust([values(required_skills=1.0)] * 3, [values()] * 3)

    assert weights.factors["required_skills"] == 1.0


def test_changes_are_limited() -> None:
    weights = adjust([values(salary=1.0)] * 500, [values(salary=0.0)] * 500)

    assert weights.factors["salary"] == MAX_FACTOR


def test_without_dismissals_the_average_candidate_is_the_comparison() -> None:
    weights = adjust([values(semantic=0.9)] * 3, [], has_affinity=True)

    assert weights.factors["semantic"] > 1
    assert weights.values["affinity"] == AFFINITY_WEIGHT
    assert sum(weights.values.values()) == pytest.approx(1.0)


# --- Diversity --------------------------------------------------------------------------------


def test_company_cap() -> None:
    companies = {1: 10, 2: 10, 3: 10, 4: 20, 5: None, 6: None, 7: None}

    assert cap_per_company([1, 2, 3, 4, 5], companies, cap=2, limit=4) == [1, 2, 4, 5]
    # Too few other jobs: skipped ones fill the places, in their order.
    assert cap_per_company([1, 2, 3, 4], companies, cap=1, limit=4) == [1, 4, 2, 3]
    # An unknown company isn't one big company.
    assert cap_per_company([5, 6, 7], companies, cap=1, limit=3) == [5, 6, 7]


# --- Explanations -----------------------------------------------------------------------------


def explained(job: Job, profile: CandidateProfile, item: JobFeatures | None = None) -> Any:
    item = item or JobFeatures(job, values())
    item.values.update(
        seniority=seniority_fit(
            job.seniority, (candidate := Candidate(profile, set(), None)).seniority
        ),
        location=location_fit(job, profile),
        salary=salary_fit(job, profile),
    )
    return explain(item, contributions(item.values, DEFAULT_WEIGHTS), candidate, ["profile"])


def test_explanation_states_facts_strongest_first() -> None:
    job = Job(seniority="senior", location="Berlin", salary_max=90_000, currency="EUR")
    item = JobFeatures(
        job,
        values(semantic=0.9, required_skills=0.6, preferred_skills=0.0),
        matched_required=["django", "python"],
        missing_required=["kafka"],
        missing_preferred=["go"],
    )
    result = explained(
        job,
        CandidateProfile(
            seniority="senior", locations=["Berlin"], salary_floor=80_000, salary_currency="EUR"
        ),
        item,
    )

    assert result.reasons == [
        "The job is similar to your titles and skills",
        "In Berlin, one of your places",
        "The level is senior, like yours",
        "2 of the 3 required skills we recognised are in your profile",
        "Pays up to 90,000 EUR",
    ]
    assert result.matched_skills == ["django", "python"]
    assert result.missing_required_skills == ["kafka"]
    assert result.missing_preferred_skills == ["go"]
    assert result.concerns == [] and result.unknown == []
    assert result.found_by == ["similar to your profile"]


def test_explanation_names_mismatches_as_concerns() -> None:
    job = Job(
        seniority="senior", location="USA", remote_type="remote", salary_max=50_000, currency="EUR"
    )
    result = explained(
        job,
        CandidateProfile(
            years_experience=1, locations=["Berlin"], salary_floor=80_000, salary_currency="EUR"
        ),
    )

    assert result.reasons == []
    assert result.concerns == [
        "The level is senior; yours is junior (estimated from 1 years of experience)",
        "Remote, but listed for USA",
        "Pays up to 50,000 EUR; you asked for 80,000",
    ]


def test_missing_data_is_reported_as_unknown_not_as_a_gap() -> None:
    result = explained(Job(), CandidateProfile(seniority="senior", locations=["Berlin"]))

    assert result.reasons == [] and result.concerns == []
    assert result.missing_required_skills == []
    assert "which skills the job requires" in result.unknown
    assert "whether the place suits you" in result.unknown
