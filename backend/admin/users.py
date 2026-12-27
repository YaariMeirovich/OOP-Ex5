"""The people of the site: list, add, edit, assign to an institution, disable and enable. Nobody is deleted here."""
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, or_

from backend.accounts import auth
from backend.admin import accounts
from backend.admin.guard import Admin, record
from backend.admin.institutions import find_active, one_line
from backend.core import access, config, hub, invites, models
from backend.core.common import FICTIONAL, iso, refuse, require, valid_email, write_lock

router = APIRouter(prefix="/api/admin/users", tags=["admin"])
PAGE = 25
Role = Literal["student", "lecturer"]


class NewUser(BaseModel):
    name: one_line(100)
    email: str = Field(max_length=254)
    institution_id: int
    role: Role
    active: bool = True


class UserChanges(BaseModel):
    name: one_line(100) | None = None
    email: str | None = Field(None, max_length=254)
    role: Role | None = None
    institution_id: int | None = None  # sent as null: not assigned to any institution


class Assignment(BaseModel):
    users: list[int] = Field(min_length=1, max_length=500)
    institution_id: int


class Filters:
    """What the list and the exported file have in common."""
    def __init__(self, q: str = "", role: Literal["", "student", "lecturer"] = "",
                 status: Literal["", "active", "blocked", "disabled"] = "", institution: int | None = None,
                 unassigned: bool = False, sort: Literal["name", "email", "role", "added", "institution"] = "name",
                 down: bool = False):
        self.words, self.role, self.status = " ".join(q.split())[:254], role, status
        self.institution, self.unassigned, self.sort, self.down = institution, unassigned, sort, down

    def place(self, query):
        if self.unassigned:
            return query.filter(models.ManagedAccount.institution_id.is_(None), models.User.email != access.super_admin())
        return query if self.institution is None else query.filter(models.ManagedAccount.institution_id == self.institution)

    def apply(self, query):
        query = self.place(query)
        if self.words:
            query = query.filter(or_(models.User.name.icontains(self.words, autoescape=True),
                                     models.User.email.icontains(self.words, autoescape=True)))
        if self.role:
            query = query.filter(models.User.role == self.role)
        if self.status:
            query = query.filter({"active": accounts.works(), "blocked": ~accounts.works(),
                                  "disabled": accounts.switched_off()}[self.status])
        order = {"name": func.lower(models.User.name), "email": models.User.email, "role": models.User.role,
                 "added": models.ManagedAccount.added_at, "institution": models.Institution.name_key}[self.sort]
        return query.order_by(order.desc() if self.down else order, func.lower(models.User.name), models.User.id)


def rows(query):
    return query.with_entities(models.User, models.ManagedAccount.added_at, models.Institution.id, models.Institution.name,
                               accounts.state())


def view(row) -> dict:
    user, added, institution_id, institution, state = row
    return {"id": user.id, "name": user.name, "email": user.email, "role": user.role, "state": state, "added_at": iso(added),
            "institution": institution_id and {"id": institution_id, "name": institution},
            "administrator": access.is_super_admin(user.email)}


def show(db, user_id: int) -> dict:
    return view(rows(accounts.people(db).filter(models.User.id == user_id)).one())


@router.get("")
def list_users(admin: Admin, db: auth.Db, filters: Annotated[Filters, Depends()], page: int = 1):
    everybody = filters.place(accounts.people(db))
    by_role = dict(everybody.with_entities(models.User.role, func.count()).group_by(models.User.role))
    found = filters.apply(accounts.people(db))
    total, page = found.count(), max(1, min(page, 1_000_000))
    return {"total": total, "page": page, "size": PAGE,
            "items": [view(row) for row in rows(found).offset((page - 1) * PAGE).limit(PAGE)],
            "counts": {"all": sum(by_role.values()), "student": by_role.get("student", 0), "lecturer": by_role.get("lecturer", 0),
                       "disabled": everybody.filter(accounts.switched_off()).count()}}


# ---- Rules for one account ----
def why_not_email(email: str) -> str | None:
    """Why no ordinary account can have this address: a word that the page and the CSV preview explain."""
    if not valid_email(email):
        return "bad_email"
    if access.is_super_admin(email):
        return "reserved"
    if invites.is_test(email) or not config.demo() and email.endswith(FICTIONAL):
        return "fictional"
    return None


EMAIL_PROBLEMS = {"bad_email": "This is not a full email address", "reserved": "This address is reserved for the administrator",
                  "fictional": "This is not the address of a real person"}


def check_email(db, email: str):
    if problem := why_not_email(email):
        refuse(422, problem.upper(), EMAIL_PROBLEMS[problem])
    if db.query(models.User).filter_by(email=email).first():
        refuse(409, "EMAIL_EXISTS", "There is already an account with this email")


def find(db, user_id: int) -> models.User:
    user = db.get(models.User, user_id)
    require(user and not invites.is_test(user.email), 404, "User not found")
    return user


def manage(db, user: models.User) -> models.ManagedAccount:
    """From the first change here the portal decides about this account. Until then nothing about it changes."""
    account = db.get(models.ManagedAccount, user.id)
    if not account:
        member = db.get(models.Member, user.email)
        account = models.ManagedAccount(user_id=user.id, active=member is None or member.active)
        db.add(account)
        db.flush()
    account.changed_at = models.utcnow()
    return account


def check_courses(db, user: models.User, institution_id: int):
    """An assignment must not put people of two institutions in one course."""
    courses = db.query(models.Course.course_id)
    if user.role == "lecturer":
        met = (db.query(models.ManagedAccount.institution_id).join(models.User)
               .join(models.StudentCourse, models.StudentCourse.student_email == models.User.email)
               .filter(models.StudentCourse.course_id.in_(courses.filter_by(lecturer_email=user.email))))
    else:
        met = (db.query(models.ManagedAccount.institution_id).join(models.User)
               .join(models.Course, models.Course.lecturer_email == models.User.email)
               .filter(models.Course.course_id.in_(
                   db.query(models.StudentCourse.course_id).filter_by(student_email=user.email))))
    if met.filter(models.ManagedAccount.institution_id.isnot(None),
                  models.ManagedAccount.institution_id != institution_id).first():
        refuse(409, "OTHER_COURSES", "This person is in a course with people of another institution, so the institution "
                                     "cannot change")


def assign(db, admin: str, user: models.User, institution: models.Institution | None) -> bool:
    account = db.get(models.ManagedAccount, user.id)
    before = account.institution if account else None
    if before is institution:
        return False
    if institution:
        check_courses(db, user, institution.id)
    account = manage(db, user)
    account.institution = institution
    detail = f"{before.name if before else '-'} → {institution.name if institution else '-'}"
    record(db, admin, "user_assigned", user, institution or before, detail)
    return True


def create(db, admin: str | None, email: str, name: str, role: str, institution_id: int, active: bool,
           now: datetime) -> models.User:
    """admin=None: no line of its own in the log, because an import writes one line for all."""
    user = models.User(email=email, name=name, role=role)
    db.add(user)
    db.flush()
    db.add(models.ManagedAccount(user_id=user.id, institution_id=institution_id, active=active, added_at=now, changed_at=now))
    if admin:
        record(db, admin, "user_added", user, institution_id)
    return user


@router.post("")
def add(body: NewUser, admin: Admin, db: auth.Db):
    """The person can sign in at once. No email is sent from here."""
    email = body.email.strip().lower()
    with write_lock(db):
        institution = find_active(db, body.institution_id)
        check_email(db, email)
        made = create(db, admin, email, body.name, body.role, institution.id, body.active, models.utcnow()).id
    return show(db, made)


@router.post("/assign")
def assign_many(body: Assignment, admin: Admin, db: auth.Db):
    """All of them or nobody."""
    with write_lock(db):
        institution = find_active(db, body.institution_id)
        changed = sum(assign(db, admin, find(db, user_id), institution) for user_id in dict.fromkeys(body.users))
    return {"changed": changed}


@router.get("/{user_id}")
def details(user_id: int, admin: Admin, db: auth.Db):
    user = find(db, user_id)
    courses = (db.query(models.Course).filter_by(lecturer_email=user.email) if user.role == "lecturer"
               else db.query(models.StudentCourse).filter_by(student_email=user.email)).count()
    return {**show(db, user_id), "courses": courses,
            "fixed": access.is_super_admin(user.email) or accounts.used(db, user.email)}


@router.patch("/{user_id}")
def edit(user_id: int, body: UserChanges, admin: Admin, db: auth.Db):
    signed_out = []
    with write_lock(db):
        user = find(db, user_id)
        email = user.email if body.email is None else body.email.strip().lower()
        if email != user.email or body.role not in (None, user.role):
            if access.is_super_admin(user.email):
                refuse(409, "ADMINISTRATOR", "The account of the administrator keeps its email and role")
            if accounts.used(db, user.email):
                refuse(409, "ACCOUNT_IN_USE", "This account already has courses or work, so its email and role cannot change. "
                                              "Add a new user instead")
            if email != user.email:
                check_email(db, email)
            signed_out = accounts.sign_out(db, [user.email])
            manage(db, user)
            changed = [word for word, is_new in (("email", email != user.email), ("role", body.role not in (None, user.role)))
                       if is_new]
            user.email, user.role = email, body.role or user.role
            db.flush()
            record(db, admin, "user_edited", user, access.institution_of(db, email), ", ".join(changed))
        if body.name is not None and body.name != user.name:
            user.name = body.name
            manage(db, user)
            db.flush()
            record(db, admin, "user_edited", user, access.institution_of(db, user.email), "name")
        if "institution_id" in body.model_fields_set:
            current = db.get(models.ManagedAccount, user.id)
            if body.institution_id != (current.institution_id if current else None):
                assign(db, admin, user, None if body.institution_id is None else find_active(db, body.institution_id))
        db.flush()
        if access.blocked(db, user.email):
            signed_out = signed_out or accounts.sign_out(db, [user.email])
    for email in signed_out:
        hub.kick(email)
    return show(db, user_id)


def switch(db, admin: str, user_id: int, active: bool) -> dict:
    signed_out = []
    with write_lock(db):
        user = find(db, user_id)
        if access.is_super_admin(user.email):
            refuse(409, "ADMINISTRATOR", "The administrator cannot be disabled")
        account = db.get(models.ManagedAccount, user.id) or manage(db, user)
        if account.active != active:
            account.active, account.changed_at = active, models.utcnow()
            record(db, admin, "user_reactivated" if active else "user_deactivated", user, account.institution_id)
        if not active:
            signed_out = accounts.sign_out(db, [user.email])
    for email in signed_out:
        hub.kick(email)
    return show(db, user_id)


@router.post("/{user_id}/deactivate")
def deactivate(user_id: int, admin: Admin, db: auth.Db):
    return switch(db, admin, user_id, False)


@router.post("/{user_id}/reactivate")
def reactivate(user_id: int, admin: Admin, db: auth.Db):
    return switch(db, admin, user_id, True)
