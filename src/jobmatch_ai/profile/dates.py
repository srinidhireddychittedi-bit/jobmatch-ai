"""Employment dates and years of experience, calculated in code.

The LLM only copies the words ("Mar 2021 - Present"). Language models are unreliable at
date arithmetic, and a calculation in code can be tested.
"""

import re
from collections.abc import Sequence
from datetime import date

from jobmatch_ai.profile.models import Experience

# First letters of month names in English, German, French and Dutch.
_MONTHS = [
    "jan", "feb|fév|fev", "mar|mär|mrz|maa|mrt", "apr|avr", "may|mai|mei", "jun|juin",
    "jul|juil", "aug|aoû|aou", "sep", "oct|okt", "nov", "dec|dez|déc",
]  # fmt: skip
_NAME = r"(?P<name>" + "|".join(_MONTHS) + r")[^\W\d_]*\.?[\s,'’-]*"
_DATE = re.compile(
    rf"(?<!\w)(?:{_NAME}|(?P<before>0?[1-9]|1[0-2])\s?[/.-]\s?)?(?P<year>(?:19|20)\d\d)"
    r"(?:[/.-](?P<after>0[1-9]|1[0-2])(?!\d))?(?!\d)",
    re.IGNORECASE,
)
_CURRENT = re.compile(
    r"\b(?:present|now|today|current(?:ly)?|ongoing|to date|since|heute|aktuell|laufend|seit"
    r"|aujourd|actuel|depuis|en cours|heden|sinds)",
    re.IGNORECASE,
)
_STATED = re.compile(
    r"(?<![\d.,-])(\d{1,2})\s?\+?\s+(?:years?|yrs|jahre|ans|jaar)(?:['’])?\s+(?:of\s+|d['’]\s?)?"
    r"(?:(?:professional|work|working|industry|relevant|berufliche)\s+)?"
    r"(?:experience|berufserfahrung|erfahrung|expérience|ervaring|werkervaring)",
    re.IGNORECASE,
)


def read_dates(quote: str) -> tuple[str | None, str | None, bool]:
    """(start, end, current) from words such as "03/2019 – Dec 2021"."""
    found = []
    for match in _DATE.finditer(quote):
        month = match["before"] or match["after"]
        if match["name"]:
            name = match["name"].lower()
            month = next(n for n, names in enumerate(_MONTHS, 1) if name in names.split("|"))
        found.append(f"{match['year']}-{int(month):02d}" if month else match["year"])
    if not found or len(found) > 2:
        return None, None, False
    if len(found) == 2:
        return found[0], found[1], False
    if _CURRENT.search(quote):
        return found[0], None, True
    # One date and nothing else: "2021". With a range we can't read ("2019-21"), say less.
    return found[0], None if re.search(r"\d\s?[-–—/]", quote) else found[0], False


def years_of_experience(jobs: Sequence[Experience], today: date) -> float | None:
    """Years covered by the dated jobs. Two jobs at the same time count once."""
    now = today.year * 12 + today.month
    spans = []
    for job in jobs:
        end = now if job.current else _month(job.end, is_end=True)
        if job.start and end is not None:
            start = _month(job.start, is_end=False)
            assert start is not None
            if start < end <= now:
                spans.append((start, end))
    if not spans:
        return None
    months, covered_until = 0, 0
    for start, end in sorted(spans):
        months += max(0, end - max(start, covered_until))
        covered_until = max(covered_until, end)
    return round(months / 12, 1)


def _month(value: str | None, *, is_end: bool) -> int | None:
    """Months since year 0. A year alone counts as its middle, so "2019 - 2021" is 2 years."""
    if value is None:
        return None
    year, _, month = value.partition("-")
    if not month:
        return int(year) * 12 + 6
    return int(year) * 12 + int(month) - (0 if is_end else 1)


def stated_years(text: str) -> float | None:
    """ "8 years of experience", if the text gives exactly one such number."""
    numbers = {int(match.group(1)) for match in _STATED.finditer(text)}
    return float(numbers.pop()) if len(numbers) == 1 else None
