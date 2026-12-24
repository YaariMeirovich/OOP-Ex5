"""Receives the membership files from `python manage.py members ... --site`. There is no page for it.

Without MEMBERS_SYNC_KEY on the server this address does not exist."""
import hmac
import os
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, ValidationError

from backend.accounts import auth, limits, members
from backend.core import config, hub

router = APIRouter(tags=["institution"])
FAILURES, WINDOW = 10, 600
MIN_KEY = 32
MAX_BYTES = 8_000_000


class Lists(BaseModel):
    lecturers: list[tuple[str, str]] = Field(max_length=members.MOST_PEOPLE)
    students: list[tuple[str, str]] = Field(max_length=members.MOST_PEOPLE)
    apply: bool = False
    digest: str = Field("", max_length=64)
    allow_many: bool = False


def key() -> str:
    return "" if config.demo() else os.getenv("MEMBERS_SYNC_KEY", "").strip()


def check():
    if key() and len(key()) < MIN_KEY:
        raise RuntimeError(f"MEMBERS_SYNC_KEY needs at least {MIN_KEY} random characters")


def allow(request: Request):
    if not key():
        raise HTTPException(404, "Not Found")
    address = limits.client_address(request)
    if limits.is_over("sync", address, FAILURES, WINDOW):
        raise HTTPException(429, "Too many wrong keys. Try again in a few minutes")
    sent = request.headers.get("authorization", "").removeprefix("Bearer ")
    if not hmac.compare_digest(sent.encode(), key().encode()):
        limits.count_and_check("sync", address, FAILURES, WINDOW)
        raise HTTPException(401, "Wrong key")


async def read_lists(request: Request) -> Lists:
    """The key is checked first; only then is the body read."""
    allow(request)
    try:
        return Lists.model_validate_json(await request.body())
    except ValidationError:
        raise HTTPException(422, "These are not two lists of [email, name]") from None


@router.post("/api/institution/members", include_in_schema=False, max_body_size=MAX_BYTES)
def receive(body: Annotated[Lists, Depends(read_lists)], db: auth.Db):
    lists = {"lecturer": body.lecturers, "student": body.students}
    try:
        changes = members.apply(db, lists, body.digest, body.allow_many) if body.apply else members.compare(db, lists)
    except members.ListError as error:
        raise HTTPException(409, str(error)) from None
    if body.apply:
        for email, _, _ in changes["deactivate"]:
            hub.kick(email)  # open lecture screens close at once
    return changes
