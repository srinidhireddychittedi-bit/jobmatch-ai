"""Accounts: register, sign in, sign out, and who is signed in. Logic: jobmatch_ai/accounts.py.

  POST /auth/register   create an account and sign in
  POST /auth/login      sign in
  POST /auth/logout     sign out (the session ends on the server too)
  GET  /auth/me         the signed-in user

The session token travels in an httpOnly cookie: page scripts can't read it, so a
cross-site-scripting bug can't steal it. SameSite=Strict keeps other sites' pages from sending
it, and app.py refuses changes from origins other than the web app's (CSRF protection).

Wrong passwords are limited three ways, so that guessing is slow but nobody can lock a user
out of the browser they normally use (docs/auth.md):
  - per email and address: 5 in 15 minutes;
  - per email from all addresses: 20 an hour, which a browser with a device cookie skips;
  - per device cookie: 5 in 15 minutes.
"""

from contextlib import suppress
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from jobmatch_ai import accounts, ratelimit
from jobmatch_ai.api.deps import (
    SESSION_COOKIE,
    CurrentUserId,
    DbSession,
    SessionCookie,
    client_ip,
    limit_ip,
)
from jobmatch_ai.api.errors import ApiError, wait_text
from jobmatch_ai.config import get_settings
from jobmatch_ai.db.models import User

router = APIRouter(prefix="/auth", tags=["auth"])

DEVICE_COOKIE = "jobmatch_device"
DeviceCookie = Annotated[str | None, Cookie(alias=DEVICE_COOKIE)]

# At least 8 characters, as NIST SP 800-63B asks; the upper limit keeps megabytes away from
# the deliberately slow hash.
Password = Annotated[str, StringConstraints(min_length=8, max_length=128)]


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(max_length=254)
    password: Password


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    id: int
    email: str
    is_admin: bool = False
    session_expires_at: datetime | None = None


def _cookie(response: Response, name: str, value: str, seconds: int) -> None:
    response.set_cookie(
        name,
        value,
        max_age=seconds,
        httponly=True,
        secure=get_settings().environment == "production",  # local development is plain http
        samesite="strict",
        path="/",
    )


def _sign_in(response: Response, db: DbSession, user: User) -> UserOut:
    now = datetime.now(UTC)
    token, expires = accounts.start_session(db, user.id, now)
    db.commit()
    _cookie(response, SESSION_COOKIE, token, int((expires - now).total_seconds()))
    device = accounts.device_token(user.id, now)
    _cookie(response, DEVICE_COOKIE, device, accounts.DEVICE_DAYS * 86400)
    return UserOut(id=user.id, email=user.email, is_admin=user.is_admin,
                   session_expires_at=expires)  # fmt: skip


@router.post("/register", status_code=201, dependencies=[Depends(limit_ip("register_ip"))])
def register(body: Credentials, response: Response, db: DbSession) -> UserOut:
    """Create an account and sign in. Says so if the email already has an account."""
    if body.password.casefold() == str(body.email).casefold():
        raise ApiError(422, "The password must not be the email address.", "invalid_input")
    email = str(body.email)
    if db.scalar(select(User.id).where(func.lower(User.email) == email.lower())):
        raise ApiError(
            409, "An account with this email already exists. Sign in instead.", "email_taken"
        )
    user = User(email=email, password_hash=accounts.hash_password(body.password))
    db.add(user)
    try:
        db.flush()
    except IntegrityError:  # two registrations at once: the unique index decides
        db.rollback()
        raise ApiError(409, "An account with this email already exists.", "email_taken") from None
    return _sign_in(response, db, user)


@router.post("/login", dependencies=[Depends(limit_ip("login_ip"))])
def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    db: DbSession,
    device: DeviceCookie = None,
) -> UserOut:
    """Wrong email and wrong password get the same answer, in about the same time."""
    account = accounts.account_key(body.email)
    here = f"{account}|ip:{client_ip(request)}"
    user = db.scalar(select(User).where(func.lower(User.email) == body.email.strip().lower()))
    known = accounts.device_of(device)
    known_device = known[1] if known and user and known[0] == user.id else None
    try:
        if known_device:
            ratelimit.check(db, "login_fail_device", f"device:{known_device}")
        else:
            ratelimit.check(db, "login_fail_account_ip", here)
            ratelimit.check(db, "login_fail_account", account)
    except ratelimit.RateLimited as exc:
        raise ApiError(
            429,
            f"Too many failed sign-ins. Try again in {wait_text(exc.retry_after)}"
            + ("." if known_device else ", or from a browser you have signed in with before."),
            "login_paused",
            headers={"Retry-After": str(exc.retry_after)},
        ) from None

    if not accounts.verify_password(body.password, user.password_hash if user else None):
        failures = [("login_fail_account", account)]
        failures.append(("login_fail_device", f"device:{known_device}") if known_device
                        else ("login_fail_account_ip", here))  # fmt: skip
        for name, who in failures:
            with suppress(ratelimit.RateLimited):  # counted; the next attempt is refused
                ratelimit.hit(db, name, who)
        db.commit()
        raise ApiError(401, "Incorrect email or password.", "invalid_credentials")
    assert user is not None
    for name, who in [("login_fail_account", account), ("login_fail_account_ip", here)]:
        ratelimit.reset(db, name, who)
    if known_device:
        ratelimit.reset(db, "login_fail_device", f"device:{known_device}")
    return _sign_in(response, db, user)


@router.post("/logout", status_code=204)
def logout(response: Response, db: DbSession, token: SessionCookie = None) -> None:
    """Ends the session on the server and removes the cookie. Harmless if not signed in."""
    if token:
        accounts.end_session(db, token, datetime.now(UTC))
        db.commit()
    response.delete_cookie(
        SESSION_COOKIE,
        path="/",
        secure=get_settings().environment == "production",
        httponly=True,
        samesite="strict",
    )


@router.get("/me")
def me(user_id: CurrentUserId, db: DbSession) -> UserOut:
    user = db.get(User, user_id)
    assert user is not None  # the session row's foreign key guarantees it
    return UserOut(id=user.id, email=user.email, is_admin=user.is_admin)
