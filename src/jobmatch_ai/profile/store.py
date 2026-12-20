"""Save, load and delete a reviewed profile, and embed it.

The profile is stored twice on purpose: whole as JSON, to show and edit it, and as columns
and `user_skills` rows, to filter and match jobs on it. Both are written in one transaction.
The uploaded file and its text are never stored.
"""

import logging
import re
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from jobmatch_ai.db.models import ProfileEmbedding, Skill, UserProfile, UserSkill
from jobmatch_ai.ingest.skills import SkillMatcher
from jobmatch_ai.ingest.text import content_hash
from jobmatch_ai.llm.embeddings import Embedder
from jobmatch_ai.profile.extraction import merge_skills
from jobmatch_ai.profile.models import CandidateProfile, SkillEntry

logger = logging.getLogger(__name__)

_LEVEL_WORDS = re.compile(
    r"\((?:senior|sr|junior|jr)\.?\)|\b(?:senior|sr|junior|jr|lead|principal|staff|intern)\b\.?",
    re.IGNORECASE,
)


@dataclass
class StoredProfile:
    profile: CandidateProfile
    matched_skills: list[str]  # in the vocabulary, so they can be compared with jobs
    embedded: bool
    updated_at: datetime


def save_profile(
    session: Session, user_id: int, profile: CandidateProfile, embedder: Embedder
) -> None:
    """Replace the user's profile. The caller commits."""
    matcher = SkillMatcher(session)
    values = {
        "resume_json": profile.model_dump(mode="json"),
        "target_titles": profile.target_titles,
        "years_experience": profile.years_experience,
        "locations": profile.locations,
        "remote_preference": profile.remote_preference,
        "salary_floor": profile.salary_floor,
        "salary_currency": profile.salary_currency,
    }
    # The upsert also locks the row, so two saves at once can't mix their skills.
    session.execute(
        insert(UserProfile)
        .values(user_id=user_id, **values)
        .on_conflict_do_update(
            index_elements=[UserProfile.user_id], set_={**values, "updated_at": func.now()}
        )
    )

    session.execute(delete(UserSkill).where(UserSkill.user_id == user_id))
    ids = {name: skill_id for skill_id, name in matcher.names.items()}
    canonical = [
        SkillEntry(name=matcher.names[skill_id], level=skill.level, years=skill.years)
        for skill in profile.skills
        for skill_id in matcher.match(skill.name)
    ]
    session.add_all(
        UserSkill(user_id=user_id, skill_id=ids[s.name], level=s.level, years=s.years)
        for s in merge_skills(canonical)
    )
    session.flush()
    embed_profile(session, user_id, profile, embedder)


def load_profile(session: Session, user_id: int, model_name: str) -> StoredProfile | None:
    row = session.get(UserProfile, user_id, populate_existing=True)
    if row is None or row.resume_json is None:
        return None
    profile = CandidateProfile.model_validate(row.resume_json)
    matched = session.scalars(
        select(Skill.name).join(UserSkill).where(UserSkill.user_id == user_id).order_by(Skill.name)
    )
    embedding = session.get(ProfileEmbedding, (user_id, model_name))
    return StoredProfile(profile, list(matched), embedding is not None, row.updated_at)


def delete_profile(session: Session, user_id: int) -> None:
    """Remove everything that came from the résumé. The user itself stays."""
    for table in (ProfileEmbedding, UserSkill, UserProfile):
        session.execute(delete(table).where(table.user_id == user_id))


# --- Embedding --------------------------------------------------------------------------


def profile_text(profile: CandidateProfile) -> str:
    """What the profile's vector stands for: the kind of work, not the person.

    The wanted titles, or else the latest one, and the skills. Seniority is left out because
    "senior" pulls the vector towards any senior job. Name, employers, schools and places
    don't say which work fits, so they are left out too.
    """
    titles = profile.target_titles or [profile.latest_title() or ""]
    titles = [" ".join(_LEVEL_WORDS.sub(" ", title).split()) or title for title in titles]
    skills = ", ".join(skill.name for skill in profile.skills)
    lines = ["; ".join(filter(None, titles)), f"Skills: {skills}" if skills else ""]
    return "\n".join(filter(None, lines))


def embed_profile(
    session: Session, user_id: int, profile: CandidateProfile, embedder: Embedder
) -> None:
    """Store the vector, unless the text is unchanged. A failure doesn't lose the profile, and
    the next recommendation tries again."""
    text = profile_text(profile)
    text_hash = content_hash({"text": text})
    stored = session.get(ProfileEmbedding, (user_id, embedder.model_name), populate_existing=True)
    if stored and stored.content_hash == text_hash:
        return
    # An old vector would describe a profile that no longer exists: better none than a wrong one.
    session.execute(delete(ProfileEmbedding).where(ProfileEmbedding.user_id == user_id))
    if not text:
        return
    try:
        # Like a job: a document. Only short search queries get BGE's query instruction.
        vector = embedder.embed_documents([text])[0]
    except Exception as exc:  # e.g. the model can't be downloaded
        logger.warning("profile embedding failed", extra={"error": type(exc).__name__})
        return
    session.execute(
        insert(ProfileEmbedding).values(
            user_id=user_id,
            model_name=embedder.model_name,
            embedding=vector,
            content_hash=text_hash,
        )
    )
