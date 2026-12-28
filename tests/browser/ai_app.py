"""The real server with a stand-in for Google, for test_practice_chat.py. The main model is always busy, so the backup answers."""
import json
import os
from pathlib import Path

import httpx

from backend.app import app
from backend.services import ai

__all__ = ["app"]
FOLDER = Path(os.environ["SMARTCLASS_DATA_DIR"])
ANSWER = """המחסנית `stack` עובדת כמו ערימת צלחות: **האחרון שנכנס יוצא ראשון**.

```python
stack = [1, 2]
stack.pop()  # 2, and this is a long line that has to scroll inside its own box on a narrow phone
```

ראו שקופית 2 בהרצאה."""


class Google:
    """Answers like httpx.Client. down.txt switches both models off, and slow.txt holds the answer until it is deleted."""
    def __init__(self, **_):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def post(self, url, headers, json):
        with open(FOLDER / "asked.jsonl", "a", encoding="utf-8") as file:
            file.write(dump({"model": url.split("/")[-1].split(":")[0], **json}) + "\n")
        request = httpx.Request("POST", url)
        if ai.fallback_model() not in url or (FOLDER / "down.txt").exists():
            return httpx.Response(503, json={"error": {"message": "busy"}}, request=request)
        for _ in range(100):
            if not (FOLDER / "slow.txt").exists():
                break
            ai.time.sleep(0.1)
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": ANSWER}]}}]}, request=request)


dump = json.dumps
ai.httpx = type("Httpx", (), {"Client": Google, "Response": httpx.Response, "TimeoutException": httpx.TimeoutException, "HTTPError": httpx.HTTPError})
