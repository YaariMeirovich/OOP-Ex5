"""How a rule of the app says no, and what may stand in a text. It imports nothing of the app, so the tables and the
routes can both use it."""
import re

from fastapi import HTTPException

MIN_GROUP = 3  # class totals about needs or answers are hidden from the lecturer below this many students


# Nobody types them: control characters, and marks that turn the order of a whole line around. The small marks that
# Hebrew keyboards have (LRM, RLM) stay, and so do new lines and tabs.
HIDDEN = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069\ufeff]")

DIRECTION = re.compile(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069\ufeff]")  # come along when Hebrew is copied from a page or Excel


def visible(text: str) -> str:
    return HIDDEN.sub("", text).strip()


def one_line(text: str) -> str:
    """For a title or a name."""
    return " ".join(visible(text).split())


def require(condition, status: int, message: str):
    if not condition:
        raise HTTPException(status, message)


def refuse(status: int, code: str, message: str):
    """An error with a stable code that the page can translate or react to."""
    raise HTTPException(status, {"code": code, "message": message})
