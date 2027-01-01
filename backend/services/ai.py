"""Gemini client: one place for the key, the model, retries and error handling.

Nothing here invents an answer. Without a key, or when Google fails, callers get a GeminiError.
"""
import json
import logging
import os
import threading
import time
from contextlib import contextmanager

import httpx

from backend.core.config import services_allowed

log = logging.getLogger("smartclass.ai")
API = "https://generativelanguage.googleapis.com"
DEFAULT_MODEL = "gemini-3.5-flash"
# Used automatically when the main model is overloaded or rate-limited.
DEFAULT_FALLBACK_MODEL = "gemini-3.5-flash-lite"
WAITS = (65, 130)  # seconds before asking again, when Google is busy or its limit for one minute is used
SEATS = threading.BoundedSemaphore(20)  # how many people may wait for an answer on the page
RETRYABLE_STATUS = {429, 500, 502, 503, 504}
HINTS = {400: "check the API key and the uploaded file",
         403: "the API key is not allowed to use Gemini",
         429: "quota exceeded, wait a minute or check billing",
         503: "Google's servers are busy, try again in a minute"}


class GeminiError(Exception):
    """Readable failure from Gemini (missing key, bad key, unknown model, quota...)."""

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


def _key() -> str:
    key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or ""
    return key.strip() if services_allowed() else ""


def ready() -> bool:
    return bool(_key())


def model() -> str:
    return (os.getenv("GEMINI_MODEL") or DEFAULT_MODEL).strip()


def fallback_model() -> str:
    return (os.getenv("GEMINI_FALLBACK_MODEL") or DEFAULT_FALLBACK_MODEL).strip()


def background(function, *args):
    """Run slow AI work in its own daemon thread.

    FastAPI's BackgroundTasks would occupy the worker threads that also answer requests."""
    threading.Thread(target=function, args=args, daemon=True).start()


@contextmanager
def seat():
    """For an answer that the person waits for on the page. Each one holds one of the 40 threads that answer all requests,
    so half of them always stay free for check-in, votes and sign-in, also when Google is slow."""
    if not SEATS.acquire(blocking=False):
        raise GeminiError("Many people are waiting for Gemini now", 503)
    try:
        yield
    finally:
        SEATS.release()


def _error(resp: httpx.Response, action: str = "", hint: str = "") -> GeminiError:
    try:
        message = str(resp.json()["error"]["message"])
    except (ValueError, KeyError, TypeError):
        message = resp.text[:200]
    return GeminiError(
        f"Gemini error {resp.status_code}{action}: {' '.join(message.split())[:600]}" + (f" ({hint})" if hint else ""),
        resp.status_code,
    )


def whole(text: str) -> str:
    """Half of an emoji, which a model may write, cannot be saved or sent. A question mark takes its place."""
    return text.encode("utf-8", "replace").decode()


def read_json(reply: str):
    """The JSON of an answer, or ValueError. A model that repeats itself may write endless brackets or digits."""
    def number(digits: str):
        return int(digits) if len(digits) < 19 else float(digits)
    try:
        data = json.loads(reply, parse_int=number)
        return json.loads(whole(json.dumps(data, ensure_ascii=False)), parse_int=number)
    except RecursionError:
        raise ValueError("the answer is nested too deep") from None


def _call(model_name: str, body: dict, timeout: float, finish: dict | None = None) -> str:
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(f"{API}/v1beta/models/{model_name}:generateContent",
                               headers={"x-goog-api-key": _key()}, json=body)
    except httpx.TimeoutException:
        raise GeminiError("Gemini did not answer in time. Try again, or use a shorter file", 504) from None
    except httpx.HTTPError as exc:
        raise GeminiError(f"Could not reach Gemini ({type(exc).__name__})", 502) from None
    if resp.status_code != 200:
        raise _error(resp, hint=f"model '{model_name}' is not available, set GEMINI_MODEL to a current model"
                     if resp.status_code == 404 else HINTS.get(resp.status_code, ""))
    try:
        data = resp.json()
        candidates = data.get("candidates") or []
        if not candidates:
            raise GeminiError(f"Gemini returned no answer ({(data.get('promptFeedback') or {}).get('blockReason', 'no answer')})")
        parts = (candidates[0].get("content") or {}).get("parts") or []
        text = "".join(p["text"] for p in parts if p.get("text") and not p.get("thought")).strip()
        if finish is not None:
            finish.update(cut=candidates[0].get("finishReason") == "MAX_TOKENS", model=model_name)
    except (ValueError, AttributeError, TypeError):
        raise GeminiError("Gemini returned an unreadable answer") from None
    if not text:
        raise GeminiError("Gemini returned an empty answer")
    return whole(text)


# Settings that some models refuse, and a word that their refusal contains. The answer matters more than the setting.
OPTIONAL = {"mediaResolution": "resolution", "thinkingConfig": "thinking", "maxOutputTokens": "output"}


def _call_without_refused(model_name: str, body: dict, timeout: float, finish: dict | None = None) -> str:
    """One try of one model. A setting that this model does not accept is dropped, and that is not counted as a try."""
    while True:
        try:
            return _call(model_name, body, timeout, finish)
        except GeminiError as error:
            config = body.get("generationConfig", {})
            refused = [name for name, word in OPTIONAL.items() if name in config and word in str(error).lower()]
            if error.status != 400 or not refused:
                raise
            config.pop(refused[0])


def generate(parts: list, json_mode: bool = False, timeout: float = 90, config: dict | None = None,
             system: str = "", history: list | None = None, tries: int = 2, backup_timeout: float | None = None,
             quick: bool = False, finish: dict | None = None) -> str:
    """Call Gemini and return the text. Raises GeminiError with Google's own message.

    Busy errors (429/5xx) and timeouts are retried once after a short pause, then the fallback model
    is tried, so a short "high demand" spike does not fail the whole request. Blocking: never call
    it on the event loop.

    A chat also gives its rules in system and the earlier messages in history, and with tries=1 the fallback model
    takes over at once. backup_timeout is for the fallback model, when it may take longer than the main one.
    With quick=True the two change places: the light model answers first, and the strong one is its backup.
    finish["cut"] says whether the answer stopped in the middle because it was too long for one answer, finish["model"] who
    answered, and finish["instead"] why the first model did not."""
    if not ready():
        raise GeminiError("Gemini API key is not configured. Add GEMINI_API_KEY to the server's environment variables")
    config = dict(config or {})
    if json_mode:
        config["responseMimeType"] = "application/json"
    body = {"contents": [*(history or []), {"role": "user", "parts": parts}]}
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    if config:
        body["generationConfig"] = config
    models = [fallback_model(), model()] if quick else [model(), fallback_model()]
    last_error = None
    if finish is not None:
        finish.pop("instead", None)
    for index, name in enumerate(dict.fromkeys(models)):
        if index:
            if finish is not None:
                finish["instead"] = str(last_error)
            log.warning("The first Gemini model did not answer (status %s), asking %s", last_error.status, name)
        for attempt in range(tries):
            try:
                return _call_without_refused(name, body, (index and backup_timeout) or timeout, finish)
            except GeminiError as exc:
                last_error = exc
                if exc.status == 404 or (exc.status == 429 and "per day" in str(exc)):
                    break  # not available, or nothing is left of it today: go straight to the fallback model
                if exc.status not in RETRYABLE_STATUS:
                    raise
                if attempt + 1 < tries:
                    time.sleep(2 + 2 * index)
    raise last_error


def patiently(ask, wait=time.sleep, waits=WAITS):
    """Ask again after a minute when Google is busy or the limit of a minute is used. ask gets the number of the try."""
    for number, delay in enumerate((*waits, 0)):
        try:
            return ask(number)
        except GeminiError as error:
            if not delay or error.status not in (429, 503):
                raise
        wait(delay)


# ---- Files API (large videos) ----
def upload_file(stream, size: int, mime: str, display_name: str) -> dict:
    """Resumable upload of an open binary file; returns the File resource."""
    with httpx.Client(timeout=httpx.Timeout(900, connect=30)) as client:
        start = client.post(f"{API}/upload/v1beta/files", headers={
            "x-goog-api-key": _key(), "X-Goog-Upload-Protocol": "resumable", "X-Goog-Upload-Command": "start",
            "X-Goog-Upload-Header-Content-Length": str(size), "X-Goog-Upload-Header-Content-Type": mime},
            json={"file": {"display_name": display_name}})
        if start.status_code != 200 or not start.headers.get("x-goog-upload-url"):
            raise _error(start, " while starting the upload")
        done = client.post(start.headers["x-goog-upload-url"], content=stream, headers={
            "Content-Length": str(size), "X-Goog-Upload-Offset": "0", "X-Goog-Upload-Command": "upload, finalize"})
        if done.status_code != 200:
            raise _error(done, " while uploading the file")
        return done.json()["file"]


def wait_until_active(file: dict, max_wait: int = 1200) -> dict:
    deadline = time.monotonic() + max_wait
    with httpx.Client(timeout=60) as client:
        while file.get("state") != "ACTIVE":
            if file.get("state") == "FAILED":
                raise GeminiError("Gemini could not process this video file. Try MP4 (H.264)")
            if time.monotonic() > deadline:
                raise GeminiError("Gemini took too long to process the video. Try a shorter or smaller file")
            time.sleep(4)
            try:
                resp = client.get(f"{API}/v1beta/{file['name']}", headers={"x-goog-api-key": _key()})
            except httpx.TransportError:
                continue  # one lost question does not lose an upload of half an hour
            if resp.status_code in RETRYABLE_STATUS:
                continue
            if resp.status_code != 200:
                raise _error(resp, " while processing the video")
            file = resp.json()
    return file


def delete_file(name: str):
    try:
        with httpx.Client(timeout=30) as client:
            client.delete(f"{API}/v1beta/{name}", headers={"x-goog-api-key": _key()})
    except httpx.HTTPError:
        pass  # Google deletes uploaded files by itself after 48 hours
