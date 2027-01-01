"""One press is saved once, also on bad Wi-Fi.

When the answer of the server is lost on the way, the page says that there is no connection and the person presses again.
The page sends the second request with the number of the first one (X-Try), and gets the answer of the first instead of
a second question, poll or course. Kept in memory, because the app runs as one process."""
import asyncio
import time
from dataclasses import dataclass, field

from fastapi import Request, Response

KEEP_SECONDS = 600
MOST = 2000  # answers in memory
LARGEST = 20_000  # bytes of an answer: what creates something answers with a few words


@dataclass
class Try:
    """One press, and its answer once there is one. None = it failed, so the next try does the work."""
    started: float = field(default_factory=time.monotonic)
    answer: asyncio.Future = field(default_factory=lambda: asyncio.get_running_loop().create_future())


class Tries:
    def __init__(self):
        self.known: dict[tuple, Try] = {}  # the oldest first

    @staticmethod
    def name_of(request: Request) -> tuple | None:
        """Two people never share a try: the cookie of the sign-in is a part of its name."""
        number, person = request.headers.get("x-try", ""), request.cookies.get("session")
        return (person, request.url.path, number) if request.method == "POST" and person and 8 <= len(number) <= 64 else None

    def forget_old(self):
        while self.known and (
            len(self.known) >= MOST or time.monotonic() - next(iter(self.known.values())).started > KEEP_SECONDS
        ):
            del self.known[next(iter(self.known))]

    async def run(self, request: Request, work) -> Response:
        name = self.name_of(request)
        if not name:
            return await work(request)
        while earlier := self.known.get(name):
            if answer := await asyncio.shield(earlier.answer):
                return Response(**answer)
        self.forget_old()
        this, answer = Try(), None
        self.known[name] = this
        try:
            response = await work(request)
            if (
                response.status_code != 200
                or "set-cookie" in response.headers
                or int(response.headers.get("content-length", LARGEST + 1)) > LARGEST
            ):
                return response
            body = b"".join([part async for part in response.body_iterator])
            answer = {"content": body, "status_code": 200, "headers": dict(response.headers)}
            return Response(**answer)
        finally:
            if not answer and self.known.get(name) is this:
                del self.known[name]
            this.answer.set_result(answer)


tries = Tries()
