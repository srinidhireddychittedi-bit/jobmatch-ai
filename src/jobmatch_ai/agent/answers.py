"""Check the model's answer against what the tools returned, and answer without the model.

`problems` reads the final text and lists what it states without support:
  - a job number (#123) that no tool returned, or a link that isn't a job's own link,
  - a number that appears nowhere in the tool results, the profile or the conversation,
  - a skill claimed as the user's that isn't in their profile, or a skill stated as a fact
    that no tool result mentions (advice such as "consider learning Go" is allowed),
  - an action ("I saved it") that didn't succeed in this turn, or one this assistant never
    does (applying, contacting an employer),
  - an employer ("at Google") that appears in no result, or a promise of an outcome.

These are word-level checks. They catch invented details, not every false sentence: "the
Berlin job pays well" passes if Berlin and a salary appear somewhere in the results. The job
cards next to the answer always come from the database.

`compose` writes a reply from the turn's verified results alone. It is used when the model is
unavailable, out of budget, or still unsupported after one correction.
"""

import re
from dataclasses import dataclass, field

from jobmatch_ai import grounding
from jobmatch_ai.ingest.skills import SkillMatcher
from jobmatch_ai.profile.extraction import find_skills

MAX_ANSWER_CHARS = 4000


@dataclass
class Evidence:
    """What this turn may state: tool results, the user's data and the conversation."""

    texts: list[str] = field(default_factory=list)
    job_ids: set[int] = field(default_factory=set)
    urls: set[str] = field(default_factory=set)
    profile_skills: set[str] = field(default_factory=set)
    skills: set[str] = field(default_factory=set)  # every skill a result or the profile names
    done: set[str] = field(default_factory=set)  # write tools that succeeded this turn

    @property
    def text(self) -> str:
        return "\n".join(self.texts)


_JOB_REF = re.compile(r"#(\d+)")
_URL = re.compile(r"https?://[^\s)\]>\"']+")
_NUMBER = re.compile(r"(?<![\w#.,])\d[\d,.'’]*(?:\s?k\b)?(\s*(?:%|years?|yrs?))?", re.I)
_SENTENCE = re.compile(r"[^.!?\n]+[.!?]?")
_ABOUT_USER = re.compile(
    r"\b(?:you have|you've|you know|you(?:'re| are) (?:skilled|experienced|proficient|an expert)"
    r"|your (?:skills?|experience|background|expertise) (?:in|with|include)|with your)\b",
    re.I,
)
_NOT_A_CLAIM = re.compile(
    r"\b(?:not|n't|lack\w*|missing|without|no|yet|learn\w*|gap|could|consider|might|try"
    r"|suggest\w*|recommend\w*|perhaps|maybe|e\.g\.|such as|course|practi[cs]e|improve|worth"
    r"|if you|would help|unknown)\b",
    re.I,
)
_SUGGESTION = re.compile(
    r"\b(?:learn\w*|could|consider|might|try|suggest\w*|recommend\w*|perhaps|maybe|course"
    r"|practi[cs]e|improve|worth|would help)\b",
    re.I,
)
# "#7 requires Selenium, which you lack" claims something about the job, whatever follows.
_REQUIRES = re.compile(
    r"\b(?:requir\w*|asks? for|needs?|must|lists?|looking for|wants?|expects?|preferred)\b", re.I
)
_CLAIMS = {
    "save_job": r"(?:saved|bookmarked|added (?:it|this|that|them)? ?to your (?:saved|list))",
    "dismiss_job": r"(?:dismissed|hidden|hid|removed)",
    "update_preferences": r"(?:updated|changed|set) your (?:preferences?|profile|location|salary)"
    r"|preferences? (?:are|have been|has been) (?:updated|changed|saved)",
    "remember": r"(?:noted|remembered|stored|will remember|'ll remember|saved that)",
}
_I_DID = r"\b(?:i(?:'ve| have| just)?|(?:has|have) been|(?:is|are) now|was|were)\s+(?:\w+\s+)?"
_NEVER = re.compile(
    rf"{_I_DID}(?:applied|submitted|sent|emailed|contacted|messaged)\b"
    r"|\byour application (?:was|has been|is) (?:sent|submitted|received|accepted)"
    r"|\bguarantee\w*|\byou will (?:get|be hired|land)\b|\bcertain to (?:get|be hired)\b",
    re.I,
)
_EMPLOYER = re.compile(r"(?<![.!?]\s)(?<=\s)at\s+([A-Z][\w&.'-]+)")


_RANGE = re.compile(r"\b(\d+)(\s*(?:-|‐|‑|–|—|to)\s*\d+\s?k\b)", re.I)


def _ranges(text: str) -> str:
    """In "65‑150k" the k belongs to both numbers (models often write U+2011, not "-")."""
    return _RANGE.sub(r"\1k\2", text)


def problems(answer: str, evidence: Evidence, matcher: SkillMatcher) -> list[str]:
    found: list[str] = []
    if not answer.strip():
        return ["the answer is empty"]
    if len(answer) > MAX_ANSWER_CHARS:
        found.append(f"the answer is longer than {MAX_ANSWER_CHARS} characters")
    for job_id in {int(i) for i in _JOB_REF.findall(answer)} - evidence.job_ids:
        found.append(f"job #{job_id} wasn't returned by a tool")
    for url in set(_URL.findall(answer)) - evidence.urls:
        found.append(f"the link {url} isn't a job's link")
    facts = evidence.text
    for match in _NUMBER.finditer(_ranges(_URL.sub(" ", answer))):
        values = grounding.amounts(match.group(0).split()[0] if match.group(1) else match.group(0))
        small = all(v <= 10 and v == int(v) for v in values) and not match.group(1)
        if values and not small and not any(grounding.states_amount(facts, v) for v in values):
            found.append(f"the number {match.group(0).strip()} isn't in any tool result")
    for sentence in _SENTENCE.findall(answer):
        skills = find_skills(sentence, matcher)
        if _ABOUT_USER.search(sentence) and not _NOT_A_CLAIM.search(sentence):
            found += [
                f"{skill} isn't in the user's profile" for skill in skills - evidence.profile_skills
            ]
        elif _REQUIRES.search(sentence) or not _SUGGESTION.search(sentence):
            found += [f"no tool result mentions {skill}" for skill in skills - evidence.skills]
    for tool, claim in _CLAIMS.items():
        if tool not in evidence.done and re.search(rf"{_I_DID}{claim}\b", answer, re.I):
            found.append(f"it says {tool} succeeded, but it didn't run successfully")
    if never := _NEVER.search(answer):
        found.append(f"'{never.group(0)}': this assistant never applies, contacts or promises")
    for name in set(_EMPLOYER.findall(answer)):
        if name.rstrip(".").casefold() not in facts.casefold():
            found.append(f"{name} isn't in any tool result")
    return list(dict.fromkeys(found))


def cited_jobs(answer: str, evidence: Evidence) -> list[int]:
    ids = [int(i) for i in _JOB_REF.findall(answer)]
    return [job_id for job_id in dict.fromkeys(ids) if job_id in evidence.job_ids]


REASONS = {
    "no_llm": "No AI service is configured, so this is a short automatic reply.",
    "provider_error": "The AI service didn't answer, so this is a short automatic reply.",
    "malformed": "The AI service's answer was unreadable, so this is a short automatic reply.",
    "budget": "This request needed more steps than allowed, so this is a short automatic reply.",
    "timeout": "This request took too long, so this is a short automatic reply.",
    "ungrounded": "The AI's answer contained details I couldn't verify, so I left it out.",
}


def compose(
    reason: str,
    confirmations: list[str],
    failures: list[str],
    questions: list[str],
    jobs: list[str],
    facts: list[str],
    letter: bool,
) -> str:
    """A reply from verified results only: confirmed actions first, then what was found."""
    parts = list(confirmations) + list(failures) + list(dict.fromkeys(questions))
    if letter:
        parts.append("Your cover letter draft is below. Fill in the parts in [square brackets].")
    if jobs:
        parts.append("Jobs found:\n" + "\n".join(f"- {line}" for line in jobs))
    parts += facts
    parts.append(REASONS.get(reason, ""))
    if not (confirmations or failures or questions or jobs or facts or letter):
        parts.append(
            "I couldn't answer this time. Search and recommendations work without me: try "
            "rephrasing, or ask for one thing at a time."
        )
    return "\n\n".join(part for part in parts if part)
