"""What the user did with jobs: save, apply, dismiss (decisions) and view.

The table is a log, but only the latest decision per job counts. Clicking "save" five times
is one opinion, and saving a job and dismissing it later means dismissed.
"""

from dataclasses import dataclass, field

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from jobmatch_ai.db.models import Interaction, Job

LIKED = ("save", "apply")
DECISIONS = (*LIKED, "dismiss")


@dataclass
class Decisions:
    liked: list[int] = field(default_factory=list)  # oldest first
    dismissed: list[int] = field(default_factory=list)

    @property
    def all(self) -> list[int]:
        return self.liked + self.dismissed


def latest_decisions(session: Session, user_id: int) -> Decisions:
    """Views don't count: opening a job shows curiosity, not an opinion."""
    latest: dict[int, str] = {}
    # A job and its copy on another site are one job.
    original = func.coalesce(Job.duplicate_of_id, Job.id)
    for job_id, kind in session.execute(
        select(original, Interaction.type)
        .join(Job, Job.id == Interaction.job_id)
        .where(Interaction.user_id == user_id, Interaction.type.in_(DECISIONS))
        .order_by(Interaction.created_at, Interaction.id)
    ):
        latest.pop(job_id, None)  # so that the newest decision comes last
        latest[job_id] = kind
    return Decisions(
        liked=[job_id for job_id, kind in latest.items() if kind in LIKED],
        dismissed=[job_id for job_id, kind in latest.items() if kind == "dismiss"],
    )


def record(session: Session, user_id: int, job_id: int, kind: str) -> Interaction:
    """Add to the log, unless the user's last entry for this job already says the same."""
    last = session.scalar(
        select(Interaction)
        .where(Interaction.user_id == user_id, Interaction.job_id == job_id)
        .order_by(Interaction.created_at.desc(), Interaction.id.desc())
        .limit(1)
    )
    if last is not None and last.type == kind:
        return last
    interaction = Interaction(user_id=user_id, job_id=job_id, type=kind)
    session.add(interaction)
    session.flush()
    return interaction


def forget(session: Session, user_id: int, job_id: int) -> None:
    """Undo everything the user did with this job and its copies."""
    job = session.get_one(Job, job_id)
    original = job.duplicate_of_id or job.id
    copies = select(Job.id).where(or_(Job.id == original, Job.duplicate_of_id == original))
    session.execute(
        delete(Interaction).where(Interaction.user_id == user_id, Interaction.job_id.in_(copies))
    )


def history(session: Session, user_id: int, limit: int) -> list[Interaction]:
    """The user's decisions, newest first. Views are left out: there are many, and they
    aren't opinions."""
    return list(
        session.scalars(
            select(Interaction)
            .where(Interaction.user_id == user_id, Interaction.type.in_(DECISIONS))
            .order_by(Interaction.created_at.desc(), Interaction.id.desc())
            .limit(limit)
        )
    )
