"""Who may use the site. Every sign-in, every request and every open lecture screen asks blocked().

1. The super admin (SUPER_ADMIN_EMAIL) is always allowed: nobody can lock the administrator out.
2. A fictional test account follows its own settings (invites.py).
3. An account that the admin portal manages follows the portal: the account and its institution must be active.
4. Everybody else follows the membership files (institution/*.csv), as before the portal.
   With ADMIN_MANAGED_ACCESS=1 only accounts of rule 3 with an institution can sign in."""
import os

from sqlalchemy.orm import Session

from backend.core import config, invites, models
from backend.core.common import FICTIONAL, same_world, valid_email

SETTING = "SUPER_ADMIN_EMAIL"


def super_admin() -> str:
    """The address of the one administrator, or an empty text: then nobody is one."""
    email = os.getenv(SETTING, "").strip().lower()
    usable = valid_email(email) and not invites.is_test(email) and (config.demo() or not email.endswith(FICTIONAL))
    return email if usable else ""


def is_super_admin(email: str) -> bool:
    return bool(email) and email == super_admin()


def problems() -> list[str]:
    """Settings that the operator should correct. The address itself is never written to a log."""
    found = []
    if not super_admin():
        if os.getenv(SETTING, "").strip():
            found.append(f"{SETTING} is not a usable email address, so the admin portal is closed")
        elif config.managed_access():
            found.append(f"ADMIN_MANAGED_ACCESS=1 without {SETTING}: nobody can add or approve accounts")
    return found


def managed(db: Session, email: str) -> models.ManagedAccount | None:
    return (db.query(models.ManagedAccount).join(models.User, models.User.id == models.ManagedAccount.user_id)
            .filter(models.User.email == email).first())


def blocked(db: Session, email: str) -> bool:
    if is_super_admin(email) or invites.is_test(email):
        return False
    account = managed(db, email)
    if account:
        if not account.active or account.institution and not account.institution.active:
            return True
        return config.managed_access() and account.institution is None
    member = db.get(models.Member, email)
    return config.managed_access() or member is not None and not member.active


def institution_of(db: Session, email: str) -> int | None:
    account = managed(db, email)
    return account.institution_id if account else None


def same_institution(db: Session, one: str, other: str) -> bool:
    """False only when both people belong to an institution and it is not the same one. An account that nobody assigned
    yet keeps the courses it has, and can still join."""
    first, second = institution_of(db, one), institution_of(db, other)
    return first is None or second is None or first == second


def may_join(db: Session, course: models.Course, email: str) -> bool:
    """Every way into a course asks this first. People of two institutions do not meet in one course."""
    return same_world(course, email) and same_institution(db, course.lecturer_email, email)
