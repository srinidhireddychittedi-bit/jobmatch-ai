"""The user's data: download all of it, or delete the account. Logic: jobmatch_ai/privacy.py.

  GET  /me/export          everything stored about the signed-in user, as a JSON file
  POST /me/account/delete  delete the account and all its data; needs the password again
                           and the word DELETE typed in

Deletion asks for the password even though the user is signed in: a session left open on a
shared computer, or a stolen cookie, must not be enough to destroy an account. Attempts are
limited per user, so the password can't be guessed this way either. POST, not DELETE, because
the request carries a body (some proxies drop bodies of DELETE requests). Cross-site requests
are refused as for every change (api/middleware.py).
"""

from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Depends, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from jobmatch_ai import accounts, privacy
from jobmatch_ai.api.auth import DEVICE_COOKIE
from jobmatch_ai.api.deps import SESSION_COOKIE, CurrentUserId, DbSession, limit_user
from jobmatch_ai.api.errors import ApiError
from jobmatch_ai.config import get_settings
from jobmatch_ai.db.models import User

router = APIRouter(prefix="/me", tags=["privacy"])


class DeleteAccountRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    password: str = Field(min_length=1, max_length=128)
    confirmation: Literal["DELETE"]


@router.get("/export", dependencies=[Depends(limit_user("export_user"))])
def export(user_id: CurrentUserId, db: DbSession) -> JSONResponse:
    data = privacy.export_user_data(db, user_id, datetime.now(UTC))
    return JSONResponse(
        data,
        headers={
            "Content-Disposition": 'attachment; filename="jobmatch-export.json"',
            "Cache-Control": "no-store",  # personal data: no copy in any cache
        },
    )


@router.post(
    "/account/delete",
    status_code=204,
    dependencies=[Depends(limit_user("account_delete_user"))],
)
def delete_account(
    body: DeleteAccountRequest, response: Response, user_id: CurrentUserId, db: DbSession
) -> None:
    user = db.get_one(User, user_id)
    if not accounts.verify_password(body.password, user.password_hash):
        raise ApiError(403, "That password is not correct. Nothing was deleted.", "wrong_password")
    privacy.delete_account(db, user_id)
    db.commit()
    secure = get_settings().environment == "production"
    for name in (SESSION_COOKIE, DEVICE_COOKIE):
        response.delete_cookie(name, path="/", secure=secure, httponly=True, samesite="strict")
