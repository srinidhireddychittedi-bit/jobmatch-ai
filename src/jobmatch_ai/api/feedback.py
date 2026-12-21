"""Explicit feedback: a thumbs up or down on a recommended job or an assistant answer.

  POST   /me/feedback          give or change feedback (one per user and target)
  GET    /me/feedback          your feedback, optionally for one job or message
  DELETE /me/feedback/{id}     take it back

Only what an evaluation needs is collected: the target, +1 or -1, an optional reason from a
fixed list and an optional short comment. Saves, dismissals and views are implicit signals
(api/recommendations.py) and are never turned into ratings here: a click is not a judgement
of relevance, and neither is a thumbs up a sign that anyone applied or was hired.
"""

from datetime import UTC, datetime
from typing import Annotated, Literal, Self

from fastapi import APIRouter, Depends, Path, Query
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from jobmatch_ai.api.deps import CurrentUserId, DbSession, limit_user
from jobmatch_ai.api.errors import ApiError
from jobmatch_ai.db.models import (
    AgentMessage,
    AgentSession,
    Feedback,
    Job,
    RecommendationImpression,
)

router = APIRouter(prefix="/me", tags=["feedback"])
Id = Annotated[int, Path(ge=1, le=2**63 - 1)]
OptionalId = Annotated[int | None, Query(ge=1, le=2**63 - 1)]

# Fixed lists: free text is optional and short, so the reasons can be counted.
JOB_REASONS = (
    "skills_match", "good_location", "interesting_role",
    "skills_mismatch", "wrong_location", "wrong_seniority", "not_interested",
)  # fmt: skip
ANSWER_REASONS = (
    "helpful", "accurate", "not_helpful", "incorrect", "missed_request", "unsafe_action",
)  # fmt: skip
MAX_COMMENT_CHARS = 500


class FeedbackIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_id: int | None = Field(None, ge=1, le=2**63 - 1)
    message_id: int | None = Field(None, ge=1, le=2**63 - 1)
    rating: Literal[-1, 1]
    reason: str | None = None
    comment: str | None = Field(None, max_length=MAX_COMMENT_CHARS)

    @model_validator(mode="after")
    def one_target(self) -> Self:
        if (self.job_id is None) == (self.message_id is None):
            raise ValueError("give either job_id or message_id")
        allowed = JOB_REASONS if self.job_id is not None else ANSWER_REASONS
        if self.reason is not None and self.reason not in allowed:
            raise ValueError(f"reason must be one of: {', '.join(allowed)}")
        self.comment = (self.comment or "").strip() or None
        return self


class FeedbackOut(BaseModel):
    id: int
    job_id: int | None
    message_id: int | None
    rating: int
    reason: str | None
    comment: str | None
    impression_id: int | None
    created_at: datetime
    updated_at: datetime | None


class FeedbackOptions(BaseModel):
    job_reasons: list[str]
    answer_reasons: list[str]
    max_comment_chars: int


@router.get("/feedback/options")
def feedback_options(user_id: CurrentUserId) -> FeedbackOptions:
    return FeedbackOptions(job_reasons=list(JOB_REASONS), answer_reasons=list(ANSWER_REASONS),
                           max_comment_chars=MAX_COMMENT_CHARS)  # fmt: skip


@router.post("/feedback", dependencies=[Depends(limit_user("feedback_user"))])
def give_feedback(body: FeedbackIn, db: DbSession, user_id: CurrentUserId) -> FeedbackOut:
    """Store feedback, or change the earlier feedback on the same target. A job must exist; a
    message must be an assistant answer in one of your own conversations (otherwise 404, as
    for one that doesn't exist)."""
    impression_id = None
    if body.job_id is not None:
        if db.get(Job, body.job_id) is None:
            raise ApiError(404, "This job doesn't exist.", "job_not_found")
        impression_id = db.scalar(
            select(RecommendationImpression.id)
            .where(RecommendationImpression.user_id == user_id,
                   RecommendationImpression.job_id == body.job_id)
            .order_by(RecommendationImpression.shown_at.desc(), RecommendationImpression.id.desc())
            .limit(1)
        )  # fmt: skip
        target, where = ["user_id", "job_id"], Feedback.job_id.is_not(None)
    else:
        if not _own_answer(db, user_id, body.message_id or 0):
            raise ApiError(404, "This answer doesn't exist.", "not_found")
        target, where = ["user_id", "message_id"], Feedback.message_id.is_not(None)

    values = {"rating": body.rating, "reason": body.reason, "comment": body.comment,
              "impression_id": impression_id}  # fmt: skip
    # One statement, so two clicks at once can't create two rows: the unique index decides.
    statement = insert(Feedback).values(
        user_id=user_id, job_id=body.job_id, message_id=body.message_id, **values
    )
    row_id = db.scalar(
        statement.on_conflict_do_update(
            index_elements=target,
            index_where=where,
            set_={**values, "updated_at": datetime.now(UTC)},
        ).returning(Feedback.id)
    )
    db.commit()
    return FeedbackOut.model_validate(db.get(Feedback, row_id), from_attributes=True)


@router.get("/feedback")
def list_feedback(
    db: DbSession, user_id: CurrentUserId, job_id: OptionalId = None, message_id: OptionalId = None
) -> list[FeedbackOut]:
    query = select(Feedback).where(Feedback.user_id == user_id)
    if job_id is not None:
        query = query.where(Feedback.job_id == job_id)
    if message_id is not None:
        query = query.where(Feedback.message_id == message_id)
    rows = db.scalars(query.order_by(Feedback.id.desc()).limit(500))
    return [FeedbackOut.model_validate(row, from_attributes=True) for row in rows]


@router.delete("/feedback/{feedback_id}", status_code=204)
def delete_feedback(feedback_id: Id, db: DbSession, user_id: CurrentUserId) -> None:
    found = db.get(Feedback, feedback_id)
    if found is None or found.user_id != user_id:
        raise ApiError(404, "Feedback not found.", "not_found")
    db.delete(found)
    db.commit()


def _own_answer(db: DbSession, user_id: int, message_id: int) -> bool:
    message = db.scalar(
        select(AgentMessage)
        .join(AgentSession, AgentSession.id == AgentMessage.session_id)
        .where(AgentMessage.id == message_id, AgentSession.user_id == user_id)
    )
    data = message.tool_calls if message is not None else None
    return (
        message is not None
        and message.role == "assistant"
        and isinstance(data, dict)
        and bool(data.get("final"))
    )
