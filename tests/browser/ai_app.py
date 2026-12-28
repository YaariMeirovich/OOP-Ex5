"""The real server with a stand-in for Google, for test_practice_chat.py and test_practice_topics.py. The first model is always busy, so its backup answers."""
import json
import os
from pathlib import Path

import httpx

from backend.app import app
from backend.services import ai

__all__ = ["app"]
FOLDER = Path(os.environ["SMARTCLASS_DATA_DIR"])
HINT = "נסו לחשוב איזה פריט נמצא למעלה."
QUESTIONS = {"questions": [{"kind": "choice", "question": f"New question {number}", "options": ["yes", "no"], "correct_option": 0,
                            "solution": "Because", "lecture": 1, "slide": 2} for number in (1, 2, 3)]}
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
        if ai.fallback_model() in url or (FOLDER / "down.txt").exists():
            return httpx.Response(503, json={"error": {"message": "busy"}}, request=request)
        for _ in range(100):
            if not (FOLDER / "slow.txt").exists():
                break
            ai.time.sleep(0.1)
        asked = json["contents"][-1]["parts"][0]["text"]
        text = dump(QUESTIONS) if "practice questions for a university" in asked else HINT if "asks for a hint" in asked else ANSWER
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": text}]}}]}, request=request)


dump = json.dumps
ai.httpx = type("Httpx", (), {"Client": Google, "Response": httpx.Response, "TimeoutException": httpx.TimeoutException, "HTTPError": httpx.HTTPError})
