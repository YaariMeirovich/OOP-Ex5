"""The code inside the check-in QR of one lecture. It changes every 10 seconds."""
import hmac

from backend.accounts import auth


class RotatingCode:
    """Nothing is stored: the server computes the code of any moment from its secret key and the lecture number."""
    SECONDS = 10

    def __init__(self, lecture_id: int):
        self.lecture_id = lecture_id

    def of_slot(self, slot: int) -> str:
        digest = hmac.digest(auth.key(), f"qr:{self.lecture_id}:{slot}".encode(), "sha256")
        return f"QR-{int.from_bytes(digest[:8], 'big') % 10**8:08d}"

    def at(self, moment: float) -> str:
        return self.of_slot(int(moment // self.SECONDS))

    def accepts(self, code: str, moment: float) -> bool:
        """The previous code works too, for scanning and network delay: a code lives at most 20 seconds."""
        slot = int(moment // self.SECONDS)
        return any(hmac.compare_digest(self.of_slot(s).encode(), code.encode()) for s in (slot, slot - 1))

    def seconds_left(self, moment: float) -> float:
        return round(self.SECONDS - moment % self.SECONDS, 2)
