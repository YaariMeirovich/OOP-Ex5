"""How a rule of the app says no. It imports nothing of the app, so the tables and the routes can both use it."""
from fastapi import HTTPException

MIN_GROUP = 3  # class totals about needs or answers are hidden from the lecturer below this many students


def require(condition, status: int, message: str):
    if not condition:
        raise HTTPException(status, message)


def refuse(status: int, code: str, message: str):
    """An error with a stable code that the page can translate or react to."""
    raise HTTPException(status, {"code": code, "message": message})
