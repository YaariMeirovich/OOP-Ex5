"""Counts events in sliding time windows, in the memory of the one server process."""
import time
from collections import defaultdict, deque
from contextlib import contextmanager
from threading import Lock

from fastapi import HTTPException
from starlette.requests import HTTPConnection

from backend.core import config
from backend.core.rules import require

LONGEST_WINDOW = 86400


def client_address(request: HTTPConnection) -> str:
    """Behind Railway every request comes from its proxy, which names the real address in X-Real-IP."""
    if config.on_railway() and (real := request.headers.get("x-real-ip", "").strip()):
        return real[:64]
    return request.client.host if request.client else ""


class RecentEvents:
    """When each event of the last day happened. Two requests of the same moment are counted one after the other."""
    MANY = 10_000

    def __init__(self):
        self._times: dict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def count_and_check(self, kind: str, key: str, limit: int, window: int) -> bool:
        """Counts one more event, or answers True when there were already too many."""
        now = time.time()
        with self._lock:
            if len(self._times) > self.MANY:
                self._forget_old(now)
            times = self._times[kind, key]
            while times and times[0] <= now - window:
                times.popleft()
            if len(times) >= limit:
                return True
            times.append(now)
            return False

    def is_over(self, kind: str, key: str, limit: int, window: int) -> bool:
        """The same question as count_and_check, without counting."""
        start = time.time() - window
        with self._lock:
            return sum(at > start for at in self._times.get((kind, key), ())) >= limit

    def take_back(self, kind: str, key: str):
        """The last event does not count after all."""
        with self._lock:
            if times := self._times.get((kind, key)):
                times.pop()

    def clear(self):
        """As after a restart of the server."""
        with self._lock:
            self._times.clear()

    def _forget_old(self, now: float):
        for old in [name for name, times in self._times.items() if not times or times[-1] < now - LONGEST_WINDOW]:
            del self._times[old]


events = RecentEvents()  # the one counter of this server process
count_and_check, is_over, take_back = events.count_and_check, events.is_over, events.take_back


@contextmanager
def counted(kind: str, key: str, limit: int, window: int, message: str):
    """One call to a service, out of a limited number. A call that the service did not answer (503) is not counted."""
    require(not count_and_check(kind, key, limit, window), 429, message)
    try:
        yield
    except HTTPException as error:
        if error.status_code == 503:
            take_back(kind, key)
        raise
