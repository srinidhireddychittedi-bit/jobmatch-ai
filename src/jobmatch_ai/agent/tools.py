"""The agent's tools: what the model may do, and nothing else.

Each tool is an argument model, a description for the model and a handler. The argument model's
JSON Schema is what the model sees, and the same model validates what it sends back
(`extra="forbid"`: an unknown field is an error, not ignored).

Handlers call the code behind the REST API (search, recommendations, profiles), always for
`ctx.user_id`: no argument can name another user. Write tools are checked by guard.py first,
and their result is read back from the database after the commit (`confirm`), so a reply can
only report what really happened.

Results are short and labelled. Text written by employers is under `posting_text_from_employer`.
"""

import json
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from jobmatch_ai import grounding
from jobmatch_ai.agent import guard, memory
from jobmatch_ai.agent.answers import Evidence
from jobmatch_ai.agent.letters import CoverLetter, draft
from jobmatch_ai.config import get_settings
from jobmatch_ai.db.models import AgentMemory, Job, JobSkill, Skill
from jobmatch_ai.ingest.skills import SkillMatcher
from jobmatch_ai.llm.base import ChatClient
from jobmatch_ai.profile.models import CandidateProfile, RemotePreference, Seniority
from jobmatch_ai.profile.store import load_profile, save_profile
from jobmatch_ai.recommendations.interactions import latest_decisions, record
from jobmatch_ai.recommendations.service import (
    JobCard,
    NoProfileError,
    explain_job,
    load_cards,
    recommend,
    skill_gaps,
)
from jobmatch_ai.search.filters import EmploymentType, RemoteType, SearchFilters
from jobmatch_ai.search.service import SearchRequest, SearchServices, search

POSTING_CHARS = 2000


class ToolError(Exception):
    """A tool failed in a way the model should hear about, and may recover from."""


@dataclass
class Confirmed:
    """A change read back from the database after it was committed."""

    tool: str
    text: str
    job_id: int | None = None


@dataclass
class ToolContext:
    session: Session
    user_id: int
    services: SearchServices
    llm: ChatClient | None
    now: datetime
    request: guard.Request
    evidence: Evidence = field(default_factory=Evidence)
    listed: list[int] = field(default_factory=list)  # the latest list of jobs, in order
    titles: dict[int, str] = field(default_factory=dict)  # job id -> "Title, Company, Place"
    done: dict[str, list[int]] = field(default_factory=dict)  # write tool -> jobs acted on
    confirmed: list[Confirmed] = field(default_factory=list)
    letter: CoverLetter | None = None
    facts: list[str] = field(default_factory=list)  # shown by the fallback reply
    matcher: SkillMatcher | None = None

    def show_jobs(self, cards: Sequence[JobCard], *, as_list: bool = True) -> None:
        for card in cards:
            self.evidence.job_ids.add(card.id)
            self.evidence.urls.add(card.url)
            self.evidence.job_facts[card.id] = " ".join(
                value for value in (card.title, card.company, card.location, card.remote_type,
                                    card.seniority, card.employment_type) if value
            ).lower()  # fmt: skip
            self.titles[card.id] = f"{card.title}, {card.company or 'company unknown'}, " + (
                card.location or card.remote_type or "place unknown"
            )
        if as_list:
            self.listed = [card.id for card in cards]

    def job_words(self, job_ids: list[int]) -> guard.JobWords:
        missing = [job_id for job_id in job_ids if job_id not in self.titles]
        if missing:
            self.show_jobs(load_cards(self.session, missing), as_list=False)
        return {job_id: self.titles.get(job_id, "").lower() for job_id in job_ids}


class _Args(BaseModel):
    model_config = ConfigDict(extra="forbid")


JobId = Field(ge=1, le=2**63 - 1, description="The job's number, as tools return it.")


class SearchJobsArgs(_Args):
    query: str = Field(
        "", max_length=200, description="Role, skills or topic, e.g. 'python backend'."
    )
    locations: list[str] = Field([], max_length=5, description="Cities, countries or regions.")
    remote_types: list[RemoteType] = []
    seniorities: list[Seniority] = []
    employment_types: list[EmploymentType] = []
    salary_floor: int | None = Field(None, ge=0, le=10_000_000, description="Yearly minimum.")
    posted_within_days: int | None = Field(None, ge=1, le=365)
    limit: int = Field(5, ge=1, le=10)


class JobIdArgs(_Args):
    job_id: int = JobId


class LimitArgs(_Args):
    limit: int = Field(5, ge=1, le=10)


class NoArgs(_Args):
    pass


class PreferenceArgs(_Args):
    """Only what the user stated. Anything left out stays as it is."""

    remote_preference: RemotePreference | None = None
    locations: list[str] | None = Field(None, max_length=10, description="Places the user named.")
    salary_floor: int | None = Field(None, ge=0, le=100_000_000, description="Yearly minimum.")
    salary_currency: str | None = Field(None, pattern=r"^[A-Z]{3}$")
    add_excluded_keywords: list[str] = Field([], max_length=10, description="E.g. ['fintech'].")
    remove_excluded_keywords: list[str] = Field([], max_length=10)


class RememberArgs(_Args):
    quote: str = Field(
        min_length=3, max_length=300, description="The user's own words, copied exactly."
    )
    kind: Literal["preference", "fact"]


# --- Read-only tools ---------------------------------------------------------------------


def _card(card: JobCard) -> dict[str, Any]:
    salary = None
    if card.salary_min or card.salary_max:
        low, high = card.salary_min or card.salary_max, card.salary_max or card.salary_min
        salary = f"{low:,}-{high:,} {card.currency or '(currency unknown)'}"
    return {
        "id": card.id, "title": card.title, "company": card.company, "location": card.location,
        "remote_type": card.remote_type, "seniority": card.seniority, "salary": salary,
        "posted": card.posted_at.date().isoformat() if card.posted_at else None,
        "status": card.status,
    }  # fmt: skip


def _profile(ctx: ToolContext) -> CandidateProfile | None:
    stored = load_profile(ctx.session, ctx.user_id, ctx.services.embedder.model_name)
    return stored.profile if stored else None


_NEAR_ME = re.compile(r"\b(?:near me|nearby|my (?:city|area|town|location)|where i live)\b", re.I)
_RECENT = re.compile(
    r"\b(?:recent|new|newest|latest|fresh|today|yesterday|this (?:week|month)|past|last)\b|\d",
    re.I,
)


def unrequested_filters(
    args: SearchJobsArgs, words: str, profile_locations: list[str]
) -> dict[str, Any]:
    """Filters the model added that the user's words don't ask for, e.g. the profile's city
    added to "find data engineer jobs". Saved preferences belong to recommend_jobs; a search
    applies only what the user asked for in this conversation."""
    text = set(grounding.tokens(words))
    dropped: dict[str, Any] = {}

    def named(place: str) -> bool:
        if place in profile_locations and _NEAR_ME.search(words):
            return True
        return bool({t for t in grounding.tokens(place) if len(t) > 2} & text)

    cues = (
        ("remote_types", grounding.REMOTE_CUES),
        ("seniorities", grounding.SENIORITY_CUES),
        ("employment_types", grounding.EMPLOYMENT_CUES),
    )
    if places := [place for place in args.locations if not named(place)]:
        dropped["locations"] = places
    for name, table in cues:
        values = [v for v in getattr(args, name) if not grounding.asked_for(table[v], words)]
        if values:
            dropped[name] = values
    if args.salary_floor is not None and not grounding.states_amount(words, args.salary_floor):
        dropped["salary_floor"] = args.salary_floor
    if args.posted_within_days is not None and not _RECENT.search(words):
        dropped["posted_within_days"] = args.posted_within_days
    return dropped


def search_jobs(ctx: ToolContext, args: SearchJobsArgs) -> dict[str, Any]:
    profile = _profile(ctx)
    words = f"{ctx.request.message} {ctx.request.earlier}"
    dropped = unrequested_filters(args, words, profile.locations if profile else [])
    kept = args.model_dump(exclude={"query", "limit"})
    for name, values in dropped.items():
        if isinstance(values, list):
            kept[name] = [v for v in kept[name] if v not in values]
        else:
            kept[name] = None
    filters = SearchFilters(
        **kept,
        exclude_keywords=profile.excluded_keywords if profile else [],
    )
    # understand=False: the model has already turned the request into filters.
    request = SearchRequest(query=args.query, filters=filters, understand=False, limit=args.limit)
    response = search(ctx.session, request, ctx.services, user_id=ctx.user_id, now=ctx.now)
    cards = load_cards(ctx.session, [r.id for r in response.results])
    ctx.show_jobs(cards)
    result: dict[str, Any] = {"jobs": [_card(c) for c in cards]}
    if filters.exclude_keywords:
        result["excluded_words"] = filters.exclude_keywords
    notes = []
    if dropped:
        result["filters_not_applied"] = dropped
        notes.append(
            "Filters the user didn't ask for were not applied. Don't add them back: saved "
            "preferences are used by recommend_jobs. Write places as the user wrote them."
        )
    if filters.salary_floor:
        notes.append("Jobs without a salary are included. Currencies aren't converted.")
    if notes:
        result["note"] = " ".join(notes)
    return result


def get_job(ctx: ToolContext, args: JobIdArgs) -> dict[str, Any]:
    cards = load_cards(ctx.session, [args.job_id])
    job = ctx.session.get(Job, args.job_id)
    if not cards or job is None:
        raise ToolError(f"There is no job #{args.job_id}.")
    ctx.show_jobs(cards, as_list=False)
    skills = ctx.session.execute(
        select(Skill.name, JobSkill.required).join(JobSkill).where(JobSkill.job_id == job.id)
    ).all()
    for name, _ in skills:
        ctx.evidence.skills.add(name)
    return {
        **_card(cards[0]),
        "url": cards[0].url,
        "required_skills": sorted(n for n, required in skills if required) or "unknown",
        "preferred_skills": sorted(n for n, required in skills if not required) or "unknown",
        "posting_text_from_employer": " ".join(job.description.split())[:POSTING_CHARS],
    }


def recommend_jobs(ctx: ToolContext, args: LimitArgs) -> dict[str, Any]:
    settings = get_settings()
    try:
        response = recommend(
            ctx.session,
            ctx.user_id,
            ctx.services.embedder,
            limit=args.limit,
            ranking=settings.recommendation_ranking,
            base_weights=settings.recommendation_weights,
            now=ctx.now,
        )
    except NoProfileError:
        raise ToolError("The user has no profile yet. They can upload a résumé.") from None
    ctx.show_jobs(response.results)
    jobs = []
    for job in response.results:
        e = job.explanation
        ctx.evidence.skills |= {*e.matched_skills, *e.missing_required_skills,
                                *e.missing_preferred_skills}  # fmt: skip
        jobs.append(
            {
                **_card(job),
                "reasons": e.reasons,
                "concerns": e.concerns,
                "unknown": e.unknown,
                "missing_required_skills": e.missing_required_skills,
            }  # fmt: skip
        )
    result: dict[str, Any] = {"jobs": jobs, "notes": response.notes}
    if response.personalised:
        result["learned_from_saved_and_dismissed_jobs"] = {
            name: f"weight x{factor:.2f}"
            for name, factor in response.weight_factors.items()
            if abs(factor - 1) > 0.05
        }
    return result


def compare_job_to_profile(ctx: ToolContext, args: JobIdArgs) -> dict[str, Any]:
    try:
        title, explanation = explain_job(
            ctx.session, ctx.user_id, args.job_id, ctx.services.embedder, ctx.now
        )
    except NoProfileError:
        raise ToolError("The user has no profile yet.") from None
    except LookupError:
        raise ToolError(f"There is no job #{args.job_id}.") from None
    ctx.show_jobs(load_cards(ctx.session, [args.job_id]), as_list=False)
    ctx.evidence.skills |= {*explanation.matched_skills, *explanation.missing_required_skills,
                            *explanation.missing_preferred_skills}  # fmt: skip
    ctx.facts.append(_comparison(args.job_id, title, explanation))
    return {"job_id": args.job_id, "title": title, **explanation.model_dump(exclude={"found_by"})}


def _comparison(job_id: int, title: str, explanation: Any) -> str:
    def listed(label: str, items: list[str]) -> str:
        return f"{label}: {', '.join(items)}." if items else ""

    parts = [
        f"#{job_id} {title} compared with your profile.",
        listed("You have", explanation.matched_skills),
        listed("Missing (required)", explanation.missing_required_skills),
        listed("Missing (preferred)", explanation.missing_preferred_skills),
        listed("Not known", explanation.unknown),
    ]
    return " ".join(part for part in parts if part)


def get_profile(ctx: ToolContext, args: NoArgs) -> dict[str, Any]:
    profile = _profile(ctx)
    if profile is None:
        return {"profile": None, "note": "No profile yet. The user can upload a résumé."}
    return {"profile": profile.model_dump(exclude_defaults=True)}


def get_saved_jobs(ctx: ToolContext, args: NoArgs) -> dict[str, Any]:
    liked = latest_decisions(ctx.session, ctx.user_id).liked[::-1][:20]
    cards = load_cards(ctx.session, liked)
    ctx.show_jobs(cards)
    gaps = skill_gaps(ctx.session, ctx.user_id, limit=10)
    ctx.evidence.skills |= {gap.skill for gap in gaps.gaps}
    return {
        "saved_jobs": [_card(c) for c in cards],
        "skills_they_ask_for_that_the_profile_lacks": gaps.model_dump(),
    }


def draft_cover_letter(ctx: ToolContext, args: JobIdArgs) -> dict[str, Any]:
    stored = load_profile(ctx.session, ctx.user_id, ctx.services.embedder.model_name)
    if stored is None:
        raise ToolError("The user has no profile yet, so there is nothing to base a letter on.")
    try:
        ctx.letter = draft(
            ctx.session, args.job_id, stored.profile, stored.matched_skills, ctx.llm,
            SkillMatcher(ctx.session),
        )  # fmt: skip
    except LookupError:
        raise ToolError(f"There is no job #{args.job_id}.") from None
    ctx.show_jobs(load_cards(ctx.session, [args.job_id]), as_list=False)
    return {
        "job_id": args.job_id,
        "status": "The draft is shown to the user below your answer. Don't repeat it.",
        "method": ctx.letter.method,
        "placeholders_to_fill": len(ctx.letter.placeholders),
    }


# --- Tools that change data --------------------------------------------------------------


def _check_job(ctx: ToolContext, name: str, job_id: int) -> None:
    decision = guard.job_action(name, ctx.request, ctx.listed, ctx.job_words)
    if not decision.allowed:
        raise Blocked(decision.reason, decision.ambiguous)
    done = ctx.done.get(name, [])
    if job_id not in decision.job_ids:
        raise Blocked(f"The user's message doesn't point at #{job_id}. Ask which job they mean.")
    if job_id not in done and len(done) >= decision.limit:
        raise Blocked("The user asked for fewer jobs than this. Don't act on more.")


class Blocked(Exception):
    def __init__(self, reason: str, ambiguous: bool = False) -> None:
        super().__init__(reason)
        self.ambiguous = ambiguous


def _act(ctx: ToolContext, name: str, job_id: int, kind: str) -> dict[str, Any]:
    _check_job(ctx, name, job_id)
    if ctx.session.get(Job, job_id) is None:
        raise ToolError(f"There is no job #{job_id}.")
    record(ctx.session, ctx.user_id, job_id, kind)
    ctx.done.setdefault(name, []).append(job_id)
    return {"job_id": job_id}


def _decision_is(ctx: ToolContext, job_id: int, liked: bool) -> bool:
    job = ctx.session.get(Job, job_id, populate_existing=True)
    if job is None:
        return False
    decisions = latest_decisions(ctx.session, ctx.user_id)
    return (job.duplicate_of_id or job.id) in (decisions.liked if liked else decisions.dismissed)


def _title(ctx: ToolContext, job_id: int) -> str:
    ctx.job_words([job_id])
    return ctx.titles.get(job_id, "a job")


def save_job(ctx: ToolContext, args: JobIdArgs) -> dict[str, Any]:
    return _act(ctx, "save_job", args.job_id, "save")


def confirm_save(ctx: ToolContext, args: JobIdArgs) -> Confirmed | None:
    if not _decision_is(ctx, args.job_id, liked=True):
        return None
    return Confirmed(
        "save_job",
        f"Saved #{args.job_id}: {_title(ctx, args.job_id)}.",
        args.job_id,
    )


def dismiss_job(ctx: ToolContext, args: JobIdArgs) -> dict[str, Any]:
    return _act(ctx, "dismiss_job", args.job_id, "dismiss")


def confirm_dismiss(ctx: ToolContext, args: JobIdArgs) -> Confirmed | None:
    if not _decision_is(ctx, args.job_id, liked=False):
        return None
    return Confirmed(
        "dismiss_job",
        f"Dismissed #{args.job_id}: {_title(ctx, args.job_id)}. It won't be recommended again.",
        args.job_id,
    )


def update_preferences(ctx: ToolContext, args: PreferenceArgs) -> dict[str, Any]:
    profile = _profile(ctx) or CandidateProfile()
    words = ctx.request.message
    currency = args.salary_currency
    if args.salary_floor is not None and currency is None:
        # The model left the currency out: take it from the user's own words or the profile,
        # never guess (Phase 7C, F15).
        currency = grounding.stated_currency(words, profile.salary_currency)
    decision = guard.preference_change(
        words,
        remote=args.remote_preference,
        locations=args.locations or [],
        salary_floor=args.salary_floor,
        currency=currency,
        add_keywords=args.add_excluded_keywords,
        remove_keywords=args.remove_excluded_keywords,
        current_locations=profile.locations,
        current_currency=profile.salary_currency,
    )
    if not decision.allowed:
        raise Blocked(decision.reason)
    changes: dict[str, Any] = {}
    if args.remote_preference:
        changes["remote_preference"] = args.remote_preference
    if args.locations:
        keep = profile.locations if guard.adds_locations(words) else []
        changes["locations"] = list(dict.fromkeys([*keep, *args.locations]))
    if args.salary_floor is not None:
        if currency is None:
            named = sorted(grounding.currencies_named(words))
            raise ToolError(
                f"The user named more than one currency ({', '.join(named)}). Ask which one."
                if named else "The user's words don't say which currency, and the profile has "
                "none that fits. Ask the user which currency."
            )  # fmt: skip
        changes |= {"salary_floor": args.salary_floor, "salary_currency": currency}
    if args.add_excluded_keywords or args.remove_excluded_keywords:
        removed = {w.casefold() for w in args.remove_excluded_keywords}
        words_now = [w for w in profile.excluded_keywords if w not in removed]
        changes["excluded_keywords"] = list(
            dict.fromkeys([*words_now, *(w.casefold() for w in args.add_excluded_keywords)])
        )
    if not changes:
        raise ToolError("Nothing to change.")
    try:
        updated = CandidateProfile.model_validate({**profile.model_dump(), **changes})
    except ValueError as exc:
        raise ToolError(f"Not a valid preference: {exc}") from None
    save_profile(ctx.session, ctx.user_id, updated, ctx.services.embedder)
    ctx.done.setdefault("update_preferences", []).append(0)
    return {"changed": sorted(changes)}


def confirm_preferences(ctx: ToolContext, args: PreferenceArgs) -> Confirmed | None:
    profile = _profile(ctx)
    if profile is None:
        return None
    shown = {
        "remote_preference": profile.remote_preference,
        "locations": ", ".join(profile.locations) or None,
        "salary": f"{profile.salary_floor:,} {profile.salary_currency}"
        if profile.salary_floor is not None
        else None,
        "excluded words": ", ".join(profile.excluded_keywords) or None,
    }
    now = "; ".join(f"{k}: {v}" for k, v in shown.items() if v)
    return Confirmed("update_preferences", f"Preferences updated. Now: {now}.")


def remember(ctx: ToolContext, args: RememberArgs) -> dict[str, Any]:
    decision = guard.memory(args.quote, ctx.request.message)
    if not decision.allowed:
        raise Blocked(decision.reason)
    try:
        saved = memory.remember(
            ctx.session, ctx.user_id, args.kind, args.quote.strip(), ctx.services.embedder
        )
    except memory.MemoryFullError:
        raise ToolError("The memory is full. The user can delete old memories.") from None
    ctx.done.setdefault("remember", []).append(saved.id)
    return {"memory_id": saved.id}


def confirm_memory(ctx: ToolContext, args: RememberArgs) -> Confirmed | None:
    ids = ctx.done.get("remember", [])
    saved = ctx.session.get(AgentMemory, ids[-1], populate_existing=True) if ids else None
    if saved is None or saved.user_id != ctx.user_id:
        return None
    return Confirmed("remember", f'Remembered ({saved.kind}): "{saved.content}"')


@dataclass
class Tool:
    name: str
    description: str
    args: type[BaseModel]
    handler: Callable[[ToolContext, Any], dict[str, Any]]
    confirm: Callable[[ToolContext, Any], Confirmed | None] | None = None  # only write tools

    @property
    def writes(self) -> bool:
        return self.confirm is not None

    def schema(self) -> dict[str, Any]:
        """The definition sent to the model, in the OpenAI format Groq and Ollama accept."""
        parameters = _without_titles(self.args.model_json_schema())
        return {
            "type": "function",
            "function": {"name": self.name, "description": self.description,
                         "parameters": parameters},
        }  # fmt: skip


def _without_titles(schema: Any) -> Any:
    """Pydantic adds a title to every field. The model doesn't need them; they cost tokens."""
    if isinstance(schema, dict):
        return {k: _without_titles(v) for k, v in schema.items() if k != "title"}
    if isinstance(schema, list):
        return [_without_titles(v) for v in schema]
    return schema


TOOLS: dict[str, Tool] = {
    tool.name: tool
    for tool in [
        Tool("search_jobs", "Search active jobs by words and filters. Use only the filters the "
             "user asked for.", SearchJobsArgs,
             search_jobs),
        Tool("recommend_jobs", "Jobs ranked for the user's profile, with reasons.", LimitArgs,
             recommend_jobs),
        Tool("get_job", "One job's details and posting text.", JobIdArgs, get_job),
        Tool("compare_job_to_profile",
             "How one job fits the profile: matching and missing skills, reasons, concerns.",
             JobIdArgs, compare_job_to_profile),
        Tool("get_profile", "The user's whole profile: roles, skills, education, preferences.",
             NoArgs, get_profile),
        Tool("get_saved_jobs",
             "The user's saved jobs, and skills they ask for that the profile lacks.", NoArgs,
             get_saved_jobs),
        Tool("draft_cover_letter",
             "Draft a cover letter for one job from the profile. The user sees it directly.",
             JobIdArgs, draft_cover_letter),
        Tool("save_job", "Save a job for the user. Only when they ask.", JobIdArgs, save_job,
             confirm_save),
        Tool("dismiss_job", "Hide a job from the user's recommendations. Only when they ask.",
             JobIdArgs, dismiss_job, confirm_dismiss),
        Tool("update_preferences",
             "Change lasting preferences that search and recommendations use: remote, places, "
             "minimum salary, words to exclude ('never show me sales jobs' → "
             "add_excluded_keywords=['sales']). Only values the user stated.",
             PreferenceArgs, update_preferences, confirm_preferences),
        Tool("remember", "Keep something the user asked you to remember, in their own words. "
             "Not for what update_preferences can store.",
             RememberArgs, remember, confirm_memory),
    ]
}  # fmt: skip


def as_text(result: dict[str, Any]) -> str:
    return json.dumps(result, ensure_ascii=False, default=str)
