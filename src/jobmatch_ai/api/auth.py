"""Accounts: register, sign in, sign out, and who is signed in. Logic: jobmatch_ai/accounts.py.

  POST /auth/register   create an account and sign in
  POST /auth/login      sign in
  POST /auth/logout     sign out (the session ends on the server too)
  GET  /auth/me         the signed-in user

The session token travels in an httpOnly cookie: page scripts can't read it, so a
cross-site-scripting bug can't steal it. SameSite=Strict keeps other sites' pages from sending
it, and app.py refuses changes from origins other than the web app's (CSRF protection).
"""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from jobmatch_ai import accounts
from jobmatch_ai.api.deps import SESSION_COOKIE, CurrentUserId, DbSession, SessionCookie
from jobmatch_ai.config import get_settings
from jobmatch_ai.db.models import User

router = APIRouter(prefix="/auth", tags=["auth"])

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
    session_expires_at: datetime | None = None


def _sign_in(response: Response, db: DbSession, user: User) -> UserOut:
    now = datetime.now(UTC)
    token, expires = accounts.start_session(db, user.id, now)
    db.commit()
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int((expires - now).total_seconds()),
        httponly=True,
        secure=get_settings().environment == "production",  # local development is plain http
        samesite="strict",
        path="/",
    )
    return UserOut(id=user.id, email=user.email, session_expires_at=expires)


@router.post("/register", status_code=201)
def register(body: Credentials, response: Response, db: DbSession) -> UserOut:
    """Create an account and sign in. Says so if the email already has an account."""
    if body.password.casefold() == str(body.email).casefold():
        raise HTTPException(422, "The password must not be the email address.")
    email = str(body.email)
    if db.scalar(select(User.id).where(func.lower(User.email) == email.lower())):
        raise HTTPException(409, "An account with this email already exists. Sign in instead.")
    user = User(email=email, password_hash=accounts.hash_password(body.password))
    db.add(user)
    try:
        db.flush()
    except IntegrityError:  # two registrations at once: the unique index decides
        db.rollback()
        raise HTTPException(409, "An account with this email already exists.") from None
    return _sign_in(response, db, user)


@router.post("/login")
def login(body: LoginRequest, response: Response, db: DbSession) -> UserOut:
    """Wrong email and wrong password get the same answer, in about the same time."""
    now = datetime.now(UTC)
    if wait := accounts.wait_before_login(db, body.email, now):
        raise HTTPException(
            429,
            f"Too many failed attempts. Try again in {max(1, wait // 60)} minute(s).",
            headers={"Retry-After": str(wait)},
        )
    user = db.scalar(select(User).where(func.lower(User.email) == body.email.strip().lower()))
    if not accounts.verify_password(body.password, user.password_hash if user else None):
        accounts.record_failure(db, body.email, now)
        db.commit()
        raise HTTPException(401, "Incorrect email or password.")
    assert user is not None
    accounts.clear_failures(db, body.email)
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
    return UserOut(id=user.id, email=user.email)
