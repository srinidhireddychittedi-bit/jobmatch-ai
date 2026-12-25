"""Limits on how often one client may do something: counted in PostgreSQL, in fixed windows.

A limit is a name, a count and a window ("search_ip": 30 per 60 s). For each request we add
one to the row (limit, who, current window) and refuse when the count passes the limit,
answering 429 with the seconds until the window ends.

Why the database and not memory: every API process sees the same counts, a restart doesn't
reset them, and old windows are deleted, so nothing grows without end. The cost is one small
write per limited request. Fixed windows can let through up to twice the limit around a
window's edge; for slowing down abuse that is good enough (docs/security.md).
"""

import hashlib
import logging
import random
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from jobmatch_ai.config import get_settings
from jobmatch_ai.db.models import RateLimitCounter

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Limit:
    count: int
    seconds: int


DEFAULT_LIMITS: dict[str, Limit] = {
    # Accounts. "ip" = per client address, "user" = per signed-in user.
    "register_ip": Limit(10, 3600),
    "login_ip": Limit(30, 900),  # every sign-in attempt from one address
    "login_fail_account_ip": Limit(5, 900),  # wrong passwords, one email, one address
    "login_fail_device": Limit(5, 900),  # wrong passwords from a known device (accounts.py)
    "login_fail_account": Limit(20, 3600),  # wrong passwords, one email, all addresses
    # Reading.
    "search_ip": Limit(30, 60),  # without an account
    "search_user": Limit(60, 60),
    "recommendations_user": Limit(30, 60),
    "job_ip": Limit(120, 60),
    # Writing and the AI.
    "resume_user": Limit(10, 3600),
    "interactions_user": Limit(120, 60),
    "feedback_user": Limit(60, 3600),
    "agent_message_user": Limit(20, 600),
    "agent_day_user": Limit(200, 86400),
    # Privacy (api/account.py). Deletion asks for the password: limited like a sign-in.
    "export_user": Limit(10, 3600),
    "account_delete_user": Limit(5, 3600),
}


class RateLimited(Exception):
    def __init__(self, name: str, retry_after: int) -> None:
        super().__init__(name)
        self.name = name
        self.retry_after = retry_after


def limit_for(name: str) -> Limit:
    override = get_settings().rate_limits.get(name)
    return Limit(*override) if override else DEFAULT_LIMITS[name]


def _key(who: str) -> str:
    return hashlib.sha256(who.encode()).hexdigest()[:32]


def _window(limit: Limit, now: datetime) -> tuple[datetime, int]:
    """The current window's start, and seconds until it ends."""
    epoch = int(now.timestamp())
    start = epoch - epoch % limit.seconds
    return datetime.fromtimestamp(start, UTC), start + limit.seconds - epoch


def hit(session: Session, name: str, who: str, now: datetime | None = None) -> None:
    """Count one request; raise RateLimited if it is over the limit. The caller commits."""
    if not get_settings().rate_limits_enabled:
        return
    now = now or datetime.now(UTC)
    limit = limit_for(name)
    start, remaining = _window(limit, now)
    statement = insert(RateLimitCounter).values(name=name, key=_key(who), window_start=start,
                                                count=1)  # fmt: skip
    count = session.scalar(
        statement.on_conflict_do_update(
            index_elements=["name", "key", "window_start"],
            set_={"count": RateLimitCounter.count + 1},
        ).returning(RateLimitCounter.count)
    )
    if random.random() < 0.02:  # now and then, forget windows that are over
        forget_old(session, now)
    if count is not None and count > limit.count:
        logger.info("rate limit reached", extra={"limit": name})  # never who
        raise RateLimited(name, max(1, remaining))


def check(session: Session, name: str, who: str, now: datetime | None = None) -> None:
    """Raise RateLimited if the limit is already used up, without counting this request."""
    if not get_settings().rate_limits_enabled:
        return
    now = now or datetime.now(UTC)
    limit = limit_for(name)
    start, remaining = _window(limit, now)
    count = session.scalar(
        select(RateLimitCounter.count).where(
            RateLimitCounter.name == name,
            RateLimitCounter.key == _key(who),
            RateLimitCounter.window_start == start,
        )
    )
    if count is not None and count >= limit.count:
        raise RateLimited(name, max(1, remaining))


def reset(session: Session, name: str, who: str) -> None:
    session.execute(
        delete(RateLimitCounter).where(
            RateLimitCounter.name == name, RateLimitCounter.key == _key(who)
        )
    )


def forget_old(session: Session, now: datetime) -> int:
    """Delete windows that ended: older than the longest window (at least a day)."""
    windows = [limit.seconds for limit in DEFAULT_LIMITS.values()]
    windows += [seconds for _, seconds in get_settings().rate_limits.values()]
    longest = max(*windows, 86400)
    result = session.execute(
        delete(RateLimitCounter).where(
            RateLimitCounter.window_start < now - timedelta(seconds=longest)
        )
    )
    return int(getattr(result, "rowcount", 0) or 0)
