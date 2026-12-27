"""The first page of the admin portal, its sign-out, and the way to the administrator's own courses."""
import os

from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import func

from backend.accounts import administrator, auth
from backend.admin import accounts
from backend.admin.guard import Admin
from backend.core import access, config, hub, models
from backend.core.common import begin_write, iso, require

router = APIRouter(prefix="/api/admin", tags=["admin"])
PAGE = 25


def own_account(db, admin: str) -> models.User | None:
    return db.query(models.User).filter_by(email=admin).first()


@router.get("/me")
def me(admin: Admin, db: auth.Db):
    user = own_account(db, admin)
    return {"email": admin, "name": os.getenv("SUPER_ADMIN_NAME", "").strip()[:100] or (user.name if user else ""),
            "workspace": user.role if user else None}


@router.get("/overview")
def overview(admin: Admin, db: auth.Db):
    """The numbers count people who can sign in now. Test accounts are never counted."""
    working = accounts.people(db).filter(accounts.works())
    by_role = dict(working.with_entities(models.User.role, func.count()).group_by(models.User.role))
    institutions = dict(db.query(models.Institution.active, func.count()).group_by(models.Institution.active))
    return {"institutions": institutions.get(True, 0), "inactive_institutions": institutions.get(False, 0),
            "lecturers": by_role.get("lecturer", 0), "students": by_role.get("student", 0), "people": sum(by_role.values()),
            "disabled": accounts.people(db).filter(accounts.switched_off()).count(),
            "unassigned": accounts.people(db).filter(models.ManagedAccount.institution_id.is_(None),
                                                     models.User.email != access.super_admin()).count(),
            "managed_access": config.managed_access()}


@router.post("/logout")
def logout(request: Request, response: Response, db: auth.Db):
    """Also ends the administrator's own lecturer or student sign-in in this browser. It needs no permission, because it
    must work after the time of the sign-in ended too."""
    begin_write(db)
    if admin := administrator.signed_in(request, db):
        administrator.close_sessions(db, admin)
    administrator.forget_browser(response)
    try:
        login = db.get(models.LoginSession, auth.read_token(request)["jti"])
    except HTTPException:
        login = None
    ended = login.id if login and access.is_super_admin(login.email) else None
    if ended:
        db.delete(login)
        response.delete_cookie("session", secure=not config.demo(), httponly=True, samesite="lax")
    db.commit()
    if ended:
        hub.kick(access.super_admin(), login_id=ended)
    return {"message": "Signed out"}


@router.post("/workspace")
def workspace(admin: Admin, response: Response, db: auth.Db):
    """Opens the lecturer or student account that the administrator already had. It is never created here."""
    user = own_account(db, admin)
    require(user, 404, "The administrator has no lecturer or student account")
    begin_write(db)
    user = own_account(db, admin)
    auth.accept_invites(db, user)
    return auth.open_session(user, response, db)


@router.get("/activity")
def activity(admin: Admin, db: auth.Db, page: int = 1, institution: int | None = None):
    rows = db.query(models.AdminAction)
    if institution is not None:
        rows = rows.filter_by(institution_id=institution)
    total, page = rows.count(), max(1, min(page, 1_000_000))
    rows = rows.order_by(models.AdminAction.id.desc()).offset((page - 1) * PAGE).limit(PAGE)
    return {"total": total, "page": page, "size": PAGE, "items": [
        {"id": row.id, "at": iso(row.at), "actor": row.actor, "action": row.action, "detail": row.detail,
         "user": row.user and {"id": row.user.id, "name": row.user.name, "email": row.user.email},
         "institution": row.institution and {"id": row.institution.id, "name": row.institution.name}} for row in rows]}
