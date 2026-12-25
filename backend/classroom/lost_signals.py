"""Who is lost right now. The answer lives only in memory, under keys that nobody can turn back into a student."""
import hmac
import secrets
from collections import Counter
from threading import Lock


class LostSignals:
    """The "I'm lost" signals of all live lectures.

    A key is an HMAC with a random key of this process, so neither the database nor any response can tell who pressed.
    A tap and a slide change happen one after the other, so a tap belongs to one slide: whoever changes the signals
    together with the lecture holds `lock`."""

    def __init__(self):
        self.lock = Lock()
        self._secret = secrets.token_bytes(32)
        self._lost: dict[int, set[bytes]] = {}
        self._ready: dict[int, int] = {}  # lecture -> the slide where 3 were lost: "Check this slide" stays until it changes
        self._resets: Counter[int] = Counter()  # grows when the lecturer clears the signals, so the phones reset their button

    def key(self, session_id: int, email: str) -> bytes:
        return hmac.digest(self._secret, f"{session_id}:{email}".encode(), "sha256")

    def count(self, session_id: int) -> int:
        return len(self._lost.get(session_id, ()))

    def is_lost(self, session_id: int, email: str) -> bool:
        return self.key(session_id, email) in self._lost.get(session_id, ())

    def mark(self, session_id: int, email: str, lost: bool) -> int:
        """Saves one tap and returns how many are lost now."""
        signals = self._lost.setdefault(session_id, set())
        (signals.add if lost else signals.discard)(self.key(session_id, email))
        return len(signals)

    def forget(self, session_ids, email: str):
        """A student who left the course no longer counts as lost."""
        with self.lock:
            for session_id in session_ids:
                self._lost.get(session_id, set()).discard(self.key(session_id, email))

    def allow_check(self, session_id: int, slide: int):
        self._ready[session_id] = slide

    def can_check(self, session_id: int, slide: int) -> bool:
        return self._ready.get(session_id) == slide

    def resets(self, session_id: int) -> int:
        return self._resets[session_id]

    def clear(self, session_id: int):
        """The slide changed, or the lecture is over."""
        self._lost.pop(session_id, None)
        self._ready.pop(session_id, None)

    def settle(self, session_id: int, clear: bool):
        """The lecturer decided about the slide on the screen."""
        self._ready.pop(session_id, None)
        if clear:
            self._lost.pop(session_id, None)
            self._resets[session_id] += 1

    def restart(self):
        """What a restart of the server does: every signal is gone."""
        for memory in (self._lost, self._ready, self._resets):
            memory.clear()


signals = LostSignals()
