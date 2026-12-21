"""Passwords, sign-in sessions and the brake on password guessing. HTTP: api/auth.py.

- Passwords are stored only as Argon2id hashes (pwdlib). Argon2 is slow on purpose and needs
  memory, so a stolen hash is expensive to guess.
- A sign-in creates an `auth_sessions` row and a JWT that names it ("sid"). The JWT proves the
  token came from us and says when it expires; the row lets us end it early (sign-out).
- Wrong passwords are counted per email and address, per email overall, and per known device
  (ratelimit.py; the rules are in api/auth.py and docs/auth.md). A "device" is a browser that
  signed in successfully before: it gets a long-lived signed cookie naming a random device id.

Docs followed: https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/ (pwdlib, PyJWT).
"""

import secrets
from datetime import datetime, timedelta

import jwt
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash
from sqlalchemy import delete
from sqlalchemy.orm import Session

from jobmatch_ai.config import get_settings
from jobmatch_ai.db.models import AuthSession

ALGORITHM = "HS256"
DEVICE_DAYS = 180

password_hash = PasswordHash.recommended()  # Argon2id
# Checked when the email is unknown, so that "no such user" takes as long as "wrong password"
# and the response time doesn't reveal which emails have accounts.
_DUMMY_HASH = password_hash.hash("not-a-real-password")
# Outside production, without a configured secret: a new random one per process. Signing in
# again after a restart is a small price; a fixed, published secret would let anyone make tokens.
_PROCESS_SECRET = secrets.token_hex(32)


def _secret() -> str:
    configured = get_settings().jwt_secret
    return configured.get_secret_value() if configured else _PROCESS_SECRET


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, stored: str | None) -> bool:
    """Always runs one Argon2 check, also when there is no stored hash."""
    ok = password_hash.verify(password, stored or _DUMMY_HASH)
    return ok and stored is not None


def start_session(session: Session, user_id: int, now: datetime) -> tuple[str, datetime]:
    """A new sign-in: returns the token and when it expires. The caller commits."""
    expires = now + timedelta(hours=get_settings().session_hours)
    sid = secrets.token_urlsafe(24)
    session.add(AuthSession(id=sid, user_id=user_id, expires_at=expires))
    # Old sessions of this user are no use to anyone.
    session.execute(
        delete(AuthSession).where(AuthSession.user_id == user_id, AuthSession.expires_at < now)
    )
    claims = {"sub": str(user_id), "sid": sid, "iat": now, "exp": expires}
    return jwt.encode(claims, _secret(), algorithm=ALGORITHM), expires


def _claims(token: str) -> dict[str, str] | None:
    try:
        # The algorithm is fixed here, never taken from the token ("alg": "none" is refused).
        claims = jwt.decode(token, _secret(), algorithms=[ALGORITHM], options={"require": ["exp"]})
    except InvalidTokenError:  # bad signature, expired, malformed
        return None
    if not isinstance(claims.get("sub"), str) or not isinstance(claims.get("sid"), str):
        return None
    return claims


def user_for_token(session: Session, token: str, now: datetime) -> int | None:
    """The user a token belongs to, if it is valid, unexpired and not signed out."""
    claims = _claims(token)
    if claims is None:
        return None
    row = session.get(AuthSession, claims["sid"])
    if row is None or row.revoked_at is not None or row.expires_at <= now:
        return None
    if str(row.user_id) != claims["sub"]:
        return None
    return row.user_id


def end_session(session: Session, token: str, now: datetime) -> None:
    """Sign out: the token stops working at once, though it hasn't expired. Caller commits."""
    claims = _claims(token)
    if claims is not None and (row := session.get(AuthSession, claims["sid"])):
        row.revoked_at = row.revoked_at or now


def account_key(email: str) -> str:
    """Who a sign-in attempt is for, as the rate limiter counts it (it stores only a hash)."""
    return "email:" + email.strip().lower()


def device_token(user_id: int, now: datetime) -> str:
    """Marks this browser as one the user signed in from. Not a session: it opens nothing."""
    claims = {"sub": str(user_id), "did": secrets.token_urlsafe(16), "typ": "device",
              "iat": now, "exp": now + timedelta(days=DEVICE_DAYS)}  # fmt: skip
    return jwt.encode(claims, _secret(), algorithm=ALGORITHM)


def device_of(token: str | None) -> tuple[int, str] | None:
    """(user id, device id) from a valid device cookie."""
    if not token:
        return None
    try:
        claims = jwt.decode(token, _secret(), algorithms=[ALGORITHM], options={"require": ["exp"]})
    except InvalidTokenError:
        return None
    sub, did = claims.get("sub"), claims.get("did")
    if claims.get("typ") != "device" or not isinstance(sub, str) or not isinstance(did, str):
        return None
    return (int(sub), did) if sub.isdigit() else None
