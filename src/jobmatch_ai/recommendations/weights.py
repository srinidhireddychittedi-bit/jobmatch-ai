"""The default weights. A module of its own, so that config.py can import it without the rest."""

# Shares of the score. See docs/recommendations.md for the reasons and the measurements.
DEFAULT_WEIGHTS: dict[str, float] = {
    "semantic": 0.50,
    "required_skills": 0.15,
    "preferred_skills": 0.05,
    "seniority": 0.10,
    "location": 0.12,
    "salary": 0.05,
    "freshness": 0.03,
}
