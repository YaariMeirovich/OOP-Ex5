"""Counts events in sliding time windows, in the memory of the one server process."""
import time
from collections import defaultdict, deque
from contextlib import contextmanager

from fastapi import HTTPException
from starlette.requests import HTTPConnection

from backend.core import config
from backend.core.rules import require

LONGEST_WINDOW = 86400
_recent: dict[tuple, deque] = defaultdict(deque)


def client_address(request: HTTPConnection) -> str:
    """Behind Railway every request comes from its proxy, which names the real address in X-Real-IP."""
    if config.on_railway() and (real := request.headers.get("x-real-ip", "").strip()):
        return real[:64]
    return request.client.host if request.client else ""


def count_and_check(kind: str, key: str, limit: int, window: int) -> bool:
    """Counts one more event, or answers True when there were already too many."""
    now = time.time()
    if len(_recent) > 10_000:
        for old in [k for k, times in list(_recent.items()) if not times or times[-1] < now - LONGEST_WINDOW]:
            _recent.pop(old, None)
    times = _recent[kind, key]
    while times and times[0] <= now - window:
        times.popleft()
    if len(times) >= limit:
        return True
    times.append(now)
    return False


def is_over(kind: str, key: str, limit: int, window: int) -> bool:
    """The same question as count_and_check, without counting."""
    return sum(at > time.time() - window for at in list(_recent.get((kind, key), ()))) >= limit


@contextmanager
def counted(kind: str, key: str, limit: int, window: int, message: str):
    """One call to a service, out of a limited number. A call that the service did not answer (503) is not counted."""
    require(not count_and_check(kind, key, limit, window), 429, message)
    try:
        yield
    except HTTPException as error:
        if error.status_code == 503 and _recent[kind, key]:
            _recent[kind, key].pop()
        raise
