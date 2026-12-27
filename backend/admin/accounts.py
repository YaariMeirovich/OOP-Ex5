"""Questions about accounts that several pages of the portal ask, as conditions of the database."""
from sqlalchemy import String, and_, case, cast, delete, false, or_
from sqlalchemy.orm import Session

from backend.core import access, config, invites, models

User, Managed, Institution, Member = models.User, models.ManagedAccount, models.Institution, models.Member
# These say how somebody signs in, and hold no work of a person.
SIGN_IN_TABLES = {"users", "login_challenges", "login_sessions", "admin_sessions"}


def people(db: Session):
    """Every real account with what the portal knows about it. The fictional test accounts are left out."""
    return (db.query(User).outerjoin(Managed, Managed.user_id == User.id)
            .outerjoin(Institution, Institution.id == Managed.institution_id)
            .outerjoin(Member, Member.email == User.email)
            .filter(~User.email.endswith(invites.DOMAIN)))


def no_place():
    """People that the administrator still has to assign. The administrator needs no institution."""
    return and_(Managed.institution_id.is_(None), User.email != access.super_admin())


def switched_off():
    """This person was disabled: here, or by the membership files before the portal managed the account."""
    return and_(User.email != access.super_admin(),
                or_(and_(Managed.user_id.isnot(None), Managed.active.is_(False)),
                    and_(Managed.user_id.is_(None), Member.email.isnot(None), Member.active.is_(False))))


def works():
    """The same answer as access.blocked(), for many people at once. A test compares the two."""
    place = and_(Managed.institution_id.isnot(None), Institution.active.is_(True))
    unassigned = false() if config.managed_access() else Managed.institution_id.is_(None)
    return or_(User.email == access.super_admin(), and_(~switched_off(), or_(place, unassigned)))


def state():
    """Why somebody can or cannot sign in, as one word for the page."""
    return case((User.email == access.super_admin(), "active"), (switched_off(), "disabled"),
                (Institution.active.is_(False), "institution_off"), (works(), "active"), else_="no_institution")


def sign_out(db: Session, emails: list[str]) -> list[str]:
    """Ends every sign-in and code. Returns whose open screens to close after the transaction."""
    gone = [email for email in emails if not access.is_super_admin(email)]
    for start in range(0, len(gone), 500):  # SQLite limits the values of one question
        some = gone[start:start + 500]
        db.execute(delete(models.LoginSession).where(models.LoginSession.email.in_(some)))
        db.execute(delete(models.LoginChallenge).where(models.LoginChallenge.email.in_(some)))
    return gone


def used(db: Session, email: str) -> bool:
    """Is there anything in the site that belongs to this address? It looks in every table with a column for an email, so a
    new feature is included by itself. Only an unused account may change its email or role."""
    for table in models.Base.metadata.sorted_tables:
        if table.name in SIGN_IN_TABLES:
            continue
        for column in table.columns:
            if column.name.endswith("email") and db.query(column).filter(column == email).first():
                return True
    names = cast(models.ClassList.people, String)  # [[email, name], ...] of an approved attendance list
    return db.query(models.ClassList).filter(names.contains(f'"{email}"', autoescape=True)).first() is not None
