"""Lets a test ask for the next sign-in code without waiting a minute. The other limits keep their counts."""
from backend.accounts import limits


def a_minute_later():
    for kind, email in list(limits.events._times):
        if kind == "code of this minute":
            limits.take_back(kind, email)
