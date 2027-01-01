"""The real server with two stand-ins, for test_email_codes.py: Brevo is a file, and the clock of the codes can be moved."""
import json
import os
import time
from pathlib import Path
from types import SimpleNamespace

import httpx

from backend.accounts import auth, limits
from backend.app import app
from backend.services import mail

__all__ = ["app"]
FOLDER = Path(os.environ["SMARTCLASS_DATA_DIR"])


def post(url, **request):
    with open(FOLDER / "sent.jsonl", "a", encoding="utf-8") as file:
        file.write(json.dumps({"url": url, "key": request["headers"]["api-key"], **request["json"]}) + "\n")
    return httpx.Response(201, request=httpx.Request("POST", url))


def now():
    later = FOLDER / "later.txt"
    return time.time() + (int(later.read_text()) if later.exists() else 0)


mail.httpx = SimpleNamespace(post=post)
auth.time = limits.time = SimpleNamespace(time=now)
