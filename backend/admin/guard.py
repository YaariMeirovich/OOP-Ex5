"""The one permission check of the admin portal, and the line that every change writes to the activity log."""
from typing import Annotated

from fastapi import Depends, HTTPException
from starlette.requests import HTTPConnection

from backend.accounts import administrator, auth
from backend.core import models


def require_admin(conn: HTTPConnection, db: auth.Db) -> str:
    """The email of the administrator. A signed-in lecturer or student is refused (403), a stranger has to sign in (401)."""
    if email := administrator.signed_in(conn, db):
        return email
    auth.identify(conn, db)
    raise HTTPException(403, "Only the administrator can do that")


Admin = Annotated[str, Depends(require_admin)]


def record(db, admin: str, action: str, user: models.User | None = None,
           institution: models.Institution | int | None = None, detail: str = ""):
    """Inside the transaction of the change, so there is never a change without its line."""
    db.add(models.AdminAction(actor=admin, action=action, user_id=user.id if user else None,
                              institution_id=getattr(institution, "id", institution), detail=detail[:300]))
