"""Institutions: add, edit, switch off and on. An institution is never deleted here."""
import re
import unicodedata
from typing import Annotated, Literal

from fastapi import APIRouter
from pydantic import AfterValidator, BaseModel
from sqlalchemy import case, func, or_

from backend.accounts import auth
from backend.admin import accounts
from backend.admin.guard import Admin, record
from backend.core import hub, models
from backend.core.common import iso, refuse, require, write_lock

router = APIRouter(prefix="/api/admin/institutions", tags=["admin"])
PAGE = 25


def one_line(limit: int, required: bool = True):
    """Trimmed text of visible letters."""
    def check(text: str) -> str:
        text = " ".join(text.split())
        if len(text) > limit or required and not text or not text.isprintable():
            raise ValueError(f"Write {'1' if required else '0'} to {limit} letters")
        return text
    return Annotated[str, AfterValidator(check)]


class NewInstitution(BaseModel):
    name: one_line(100)
    english_name: one_line(100, required=False) = ""
    short_name: one_line(20, required=False) = ""


class InstitutionChanges(BaseModel):
    name: one_line(100) | None = None
    english_name: one_line(100, required=False) | None = None
    short_name: one_line(20, required=False) | None = None


def key_of(name: str) -> str:
    """"Tel-Aviv  University" and "tel aviv university" are one name."""
    return re.sub(r"[\W_]+", " ", unicodedata.normalize("NFKC", name).casefold()).strip()


def check_name(db, name: str, english_name: str, but: int = 0) -> str:
    """The key to store. Refuses a name that another institution already has, in either language."""
    key = key_of(name)
    require(key, 422, "The name needs at least one letter")
    wanted = {key, key_of(english_name)} - {""}
    others = db.query(models.Institution.name, models.Institution.english_name).filter(models.Institution.id != but)
    if any(wanted & {key_of(one), key_of(two)} for one, two in others):
        refuse(409, "SAME_INSTITUTION", "An institution with this name already exists")
    return key


def find(db, institution_id: int) -> models.Institution:
    found = db.get(models.Institution, institution_id)
    require(found, 404, "Institution not found")
    return found


def find_active(db, institution_id: int) -> models.Institution:
    found = find(db, institution_id)
    if not found.active:
        refuse(409, "INSTITUTION_OFF", "This institution is disabled. Reactivate it first")
    return found


def counted(db):
    """Every institution with its numbers, in one question to the database."""
    count = (accounts.people(db).filter(models.ManagedAccount.institution_id.isnot(None))
             .with_entities(models.ManagedAccount.institution_id.label("id"), func.count().label("people"),
                            func.sum(case((models.User.role == "lecturer", 1), else_=0)).label("lecturers"),
                            func.sum(case((models.User.role == "student", 1), else_=0)).label("students"),
                            func.sum(case((accounts.switched_off(), 1), else_=0)).label("disabled"))
             .group_by(models.ManagedAccount.institution_id).subquery())
    columns = {name: func.coalesce(count.c[name], 0) for name in ("lecturers", "students", "people", "disabled")}
    query = db.query(models.Institution, *(column.label(name) for name, column in columns.items()))
    return query.outerjoin(count, count.c.id == models.Institution.id), columns


def view(row) -> dict:
    institution, lecturers, students, people, disabled = row
    return {"id": institution.id, "name": institution.name, "english_name": institution.english_name,
            "short_name": institution.short_name, "active": institution.active, "created_at": iso(institution.created_at),
            "updated_at": iso(institution.updated_at), "lecturers": lecturers, "students": students, "people": people,
            "disabled": disabled}


def show(db, institution_id: int) -> dict:
    return view(counted(db)[0].filter(models.Institution.id == institution_id).one())


@router.get("")
def list_institutions(admin: Admin, db: auth.Db, q: str = "", status: Literal["", "active", "inactive"] = "",
                      sort: Literal["name", "lecturers", "students", "people"] = "name", down: bool = False, page: int = 1):
    query, columns = counted(db)
    if words := " ".join(q.split())[:100]:
        query = query.filter(or_(*(column.icontains(words, autoescape=True) for column in (
            models.Institution.name, models.Institution.english_name, models.Institution.short_name))))
    if status:
        query = query.filter(models.Institution.active.is_(status == "active"))
    order = models.Institution.name_key if sort == "name" else columns[sort]
    total, page = query.count(), max(1, min(page, 1_000_000))
    rows = query.order_by(order.desc() if down else order, models.Institution.id).offset((page - 1) * PAGE).limit(PAGE)
    return {"total": total, "page": page, "size": PAGE, "items": [view(row) for row in rows]}


@router.get("/choices")
def choices(admin: Admin, db: auth.Db):
    """For the lists in the forms: names only."""
    rows = db.query(models.Institution).order_by(models.Institution.name_key)
    return [{"id": row.id, "name": row.name, "active": row.active} for row in rows]


@router.post("")
def add(body: NewInstitution, admin: Admin, db: auth.Db):
    with write_lock(db):
        key = check_name(db, body.name, body.english_name)
        institution = models.Institution(**body.model_dump(), name_key=key)
        db.add(institution)
        db.flush()
        record(db, admin, "institution_added", institution=institution)
        made = institution.id
    return show(db, made)


@router.get("/{institution_id}")
def details(institution_id: int, admin: Admin, db: auth.Db):
    find(db, institution_id)
    return show(db, institution_id)


@router.patch("/{institution_id}")
def edit(institution_id: int, body: InstitutionChanges, admin: Admin, db: auth.Db):
    with write_lock(db):
        institution = find(db, institution_id)
        before = institution.name
        new = {name: value for name, value in body.model_dump(exclude_none=True).items() if value != getattr(institution, name)}
        if new:
            institution.name_key = check_name(db, new.get("name", before), new.get("english_name", institution.english_name),
                                              but=institution.id)
            for name, value in new.items():
                setattr(institution, name, value)
            institution.updated_at = models.utcnow()
            renamed = "name" in new
            record(db, admin, "institution_renamed" if renamed else "institution_edited", institution=institution,
                   detail=f"{before} → {institution.name}" if renamed else "")
    return show(db, institution_id)


def switch(db, admin: str, institution_id: int, active: bool) -> dict:
    """The accounts keep their own setting, so whoever was disabled alone stays disabled."""
    signed_out = []
    with write_lock(db):
        institution = find(db, institution_id)
        if institution.active != active:
            institution.active, institution.updated_at = active, models.utcnow()
            people = [email for email, in db.query(models.User.email).join(models.ManagedAccount).filter(
                models.ManagedAccount.institution_id == institution_id)]
            if not active:
                signed_out = accounts.sign_out(db, people)
            record(db, admin, "institution_reactivated" if active else "institution_deactivated", institution=institution,
                   detail=str(len(people)))
    for email in signed_out:
        hub.kick(email)
    return show(db, institution_id)


@router.post("/{institution_id}/deactivate")
def deactivate(institution_id: int, admin: Admin, db: auth.Db):
    return switch(db, admin, institution_id, False)


@router.post("/{institution_id}/reactivate")
def reactivate(institution_id: int, admin: Admin, db: auth.Db):
    return switch(db, admin, institution_id, True)
