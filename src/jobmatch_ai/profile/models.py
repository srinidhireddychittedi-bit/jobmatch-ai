"""The candidate profile: what a user reviews, what is stored, what later phases read.

This model is strict. A wrong value is refused with an error that names the field, so a
typing mistake never silently becomes "unknown". The model the LLM fills in is a different,
lenient one (extraction.py), because an LLM's slip should cost one value, not the whole résumé.
"""

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

# One line of text. Control characters have no place in a name, and Postgres rejects \x00.
Line = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=200, pattern=r"^[^\x00-\x1f\x7f]*$"
    ),
]
YearOrMonth = Annotated[str, StringConstraints(pattern=r"^(19|20)\d\d(-(0[1-9]|1[0-2]))?$")]
Years = Annotated[float, Field(ge=0, le=60)]
Level = Literal["beginner", "intermediate", "advanced", "expert"]
Seniority = Literal["intern", "junior", "mid", "senior", "lead", "principal"]
RemotePreference = Literal["onsite", "hybrid", "remote"]
# A word or short phrase the user never wants to see in jobs, e.g. "fintech".
Keyword = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_lower=True,
        min_length=2,
        max_length=50,
        pattern=r"^[^\x00-\x1f\x7f]*$",
    ),
]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SkillEntry(_Strict):
    name: Line
    level: Level | None = None
    years: Years | None = None


class Experience(_Strict):
    title: Line
    company: Line | None = None
    start: YearOrMonth | None = None  # "2021" or "2021-04", as precise as the résumé
    end: YearOrMonth | None = None
    current: bool = False

    @model_validator(mode="after")
    def check_dates(self) -> Self:
        if self.current and self.end:
            raise ValueError("a current job has no end date")
        # Compare years if either date has only a year.
        if self.start and self.end:
            length = min(len(self.start), len(self.end))
            if self.end[:length] < self.start[:length]:
                raise ValueError("the end date is before the start date")
        return self


class Education(_Strict):
    degree: Line | None = None
    field: Line | None = None
    institution: Line | None = None


class CandidateProfile(_Strict):
    target_titles: list[Line] = Field(default=[], max_length=10)
    seniority: Seniority | None = None
    years_experience: Years | None = None
    skills: list[SkillEntry] = Field(default=[], max_length=100)
    experience: list[Experience] = Field(default=[], max_length=30)
    education: list[Education] = Field(default=[], max_length=10)
    certifications: list[Line] = Field(default=[], max_length=30)
    locations: list[Line] = Field(default=[], max_length=10)
    remote_preference: RemotePreference | None = None
    salary_floor: int | None = Field(default=None, ge=0, le=100_000_000)  # per year
    salary_currency: Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")] | None = None
    # Jobs with these words in the title, text or company name are never shown.
    excluded_keywords: list[Keyword] = Field(default=[], max_length=20)

    @model_validator(mode="after")
    def check_salary(self) -> Self:
        if (self.salary_floor is None) != (self.salary_currency is None):
            raise ValueError("salary_floor and salary_currency belong together")
        return self

    def latest_title(self) -> str | None:
        """The current job, or else the one that ended last."""
        if not self.experience:
            return None
        return max(self.experience, key=lambda e: (e.current, e.end or "", e.start or "")).title
