"""Résumé upload and candidate profile. The logic lives in jobmatch_ai/profile/.

Two steps, so nothing is stored that the user hasn't seen:
  1. POST /me/resume reads a file and returns a draft. Nothing is saved.
  2. PUT /me/profile saves the profile after the user has corrected it.
"""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from jobmatch_ai.api.deps import CurrentUserId, DbSession, EmbedderDep, ResumeLLM
from jobmatch_ai.ingest.skills import SkillMatcher
from jobmatch_ai.profile.documents import (
    MAX_FILE_BYTES,
    MAX_TEXT_CHARS,
    ResumeError,
    read_resume,
    remove_contact_details,
)
from jobmatch_ai.profile.extraction import draft_profile
from jobmatch_ai.profile.models import CandidateProfile
from jobmatch_ai.profile.store import delete_profile, load_profile, save_profile

router = APIRouter(prefix="/me", tags=["profile"])


class DraftResponse(BaseModel):
    profile: CandidateProfile
    method: str
    unmatched_skills: list[str]
    removed: list[str]
    notes: list[str]


class ProfileResponse(BaseModel):
    profile: CandidateProfile
    matched_skills: list[str]
    embedded: bool
    updated_at: datetime


# The limit counts the whole request, so it leaves some room around the file. It stops an
# oversized upload while it arrives; read_resume then checks the file itself.
@router.post("/resume", max_body_size=MAX_FILE_BYTES + 100_000)
def read_resume_file(
    file: Annotated[UploadFile, File(description="PDF or DOCX, at most 5 MB")],
    db: DbSession,
    llm: ResumeLLM,
    user_id: CurrentUserId,  # signed in only: reading a résumé can use the LLM quota
    use_ai: Annotated[bool, Form()] = False,
) -> DraftResponse:
    """Read a résumé and return a draft profile to review. Nothing is saved.

    With `use_ai`, the text is sent to the configured LLM provider. Email, phone, links and
    labelled personal details are removed first, but a name or an unlabelled address may remain.
    Without it, simple rules run on this server and only find known skills and stated years.
    """
    try:
        resume = read_resume(file.file.read())
    except ResumeError as exc:
        raise HTTPException(422, str(exc)) from exc
    draft = draft_profile(
        remove_contact_details(resume.text), SkillMatcher(db), llm if use_ai else None
    )
    if use_ai and llm is None:
        draft.notes.append("No AI service is configured, so simple rules were used.")
    if resume.truncated:
        draft.notes.append(f"Only the first {MAX_TEXT_CHARS:,} characters were read.")
    return DraftResponse(
        profile=draft.profile,
        method=draft.method,
        unmatched_skills=draft.unmatched_skills,
        removed=draft.removed,
        notes=draft.notes,
    )


@router.put("/profile", max_body_size=200_000)
def put_profile(
    profile: CandidateProfile, db: DbSession, user_id: CurrentUserId, embedder: EmbedderDep
) -> ProfileResponse:
    """Save the reviewed profile, replacing the old one. Invalid values are refused (422)."""
    save_profile(db, user_id, profile, embedder)
    db.commit()
    return _stored(db, user_id, embedder)


@router.get("/profile")
def get_profile(db: DbSession, user_id: CurrentUserId, embedder: EmbedderDep) -> ProfileResponse:
    return _stored(db, user_id, embedder)


@router.delete("/profile", status_code=204)
def remove_profile(db: DbSession, user_id: CurrentUserId) -> None:
    """Delete the profile, its skills and its embedding."""
    delete_profile(db, user_id)
    db.commit()


def _stored(db: DbSession, user_id: int, embedder: EmbedderDep) -> ProfileResponse:
    stored = load_profile(db, user_id, embedder.model_name)
    if stored is None:
        raise HTTPException(404, "There is no profile yet. Upload a résumé or enter one.")
    return ProfileResponse.model_validate(stored, from_attributes=True)
