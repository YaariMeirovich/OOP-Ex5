"""One WebSocket room per lecture. Runs inside a single worker process.

Any request handler (sync or async) calls publish(session_id) after its commit. The room then builds
one snapshot for each role (and one for each group of students who voted) and sends it to everybody. Bursts such as
100 votes in a second are merged, so the work does not grow with votes x listeners.
"""
import asyncio
import json
import logging
from collections.abc import Callable
from dataclasses import dataclass, field

from backend.core import invites

MERGE_SECONDS = 0.1
SEND_TIMEOUT = 5
RETRY_SECONDS = 1
# Open screens of test accounts that need no code: in all, and from one address (a whole class can share one).
# The lecturer and the projector have places of their own, so students never shut them out.
PUBLIC_SCREENS = {"student": (300, 100), "staff": (60, 20)}

log = logging.getLogger("smartclass.hub")
_loop: asyncio.AbstractEventLoop | None = None
_rooms: dict[int, "Room"] = {}
_small_tasks: set[asyncio.Future] = set()
# live.py registers: session_id -> the view of each role, or None if the lecture is gone. A key can also be the email of
# one student, whose view differs from the others. Students with the same view share one dict, so it is written once.
snapshot: Callable[[int], dict | None] = lambda session_id: None


@dataclass(eq=False)
class Client:
    socket: object
    email: str
    role: str
    login_id: str
    address: str = ""
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    latest: str | None = None               # newest snapshot not sent yet; older ones are skipped
    sender: asyncio.Task | None = None

    async def send(self, text: str):
        async with self.lock:
            await self.socket.send_text(text)


class Room:
    def __init__(self, session_id: int):
        self.session_id = session_id
        self.clients: set[Client] = set()
        self.dirty = asyncio.Event()
        self.task = asyncio.create_task(self.run())

    async def run(self):
        while True:
            await self.dirty.wait()
            self.dirty.clear()
            try:
                views = await asyncio.to_thread(snapshot, self.session_id)
            except Exception:
                log.exception("Could not read lecture %s, trying again", self.session_id)
                self.dirty.set()
                await asyncio.sleep(RETRY_SECONDS)
                continue
            if views is None:
                for client in self.clients.copy():
                    await drop(client, self.session_id, 4404)
                continue
            texts = {
                id(view): json.dumps({"type": "state", **view}) for view in {id(view): view for view in views.values()}.values()
            }
            for client in self.clients:
                client.latest = texts[id(views.get(client.email) or views[client.role])]
                if client.sender is None or client.sender.done():
                    client.sender = asyncio.create_task(self.deliver(client))
            await asyncio.sleep(MERGE_SECONDS)

    async def deliver(self, client: Client):
        """One task per screen, so a slow phone never delays the others."""
        try:
            while client.latest is not None and client in self.clients:
                text, client.latest = client.latest, None
                await asyncio.wait_for(client.send(text), SEND_TIMEOUT)
        except Exception:  # closed or stalled phone: it reconnects and receives a fresh snapshot
            await drop(client, self.session_id, 1011)


def start():
    global _loop
    _loop = asyncio.get_running_loop()


async def stop():
    global _loop
    _loop = None
    for room in list(_rooms.values()):
        room.task.cancel()
        for client in room.clients:
            if client.sender:
                client.sender.cancel()
    _rooms.clear()


def join(session_id: int, client: Client):
    room = _rooms.get(session_id) or _rooms.setdefault(session_id, Room(session_id))
    room.clients.add(client)
    room.dirty.set()


def leave(session_id: int, client: Client):
    room = _rooms.get(session_id)
    if room:
        room.clients.discard(client)
        if client.sender:
            client.sender.cancel()
        if not room.clients:
            room.task.cancel()
            del _rooms[session_id]


def crowded(address: str, role: str) -> bool:
    """Visitors without a code cannot take all connections of the server."""
    staff = role != "student"
    in_all, per_address = PUBLIC_SCREENS["staff" if staff else "student"]
    screens = [c.address for room in _rooms.values() for c in room.clients
               if (c.role != "student") == staff and invites.is_open(c.email)]
    return len(screens) >= in_all or screens.count(address) >= per_address


def is_joined(session_id: int, client: Client) -> bool:
    """False when the hub gave up on this connection."""
    room = _rooms.get(session_id)
    return bool(room and client in room.clients)


def online(session_id: int) -> int:
    room = _rooms.get(session_id)
    # copy(): this runs in worker threads while screens join and leave on the event loop
    return len({c.email for c in room.clients.copy() if c.role == "student"}) if room else 0


async def drop(client: Client, session_id: int, code: int):
    room = _rooms.get(session_id)
    if room:
        room.clients.discard(client)
    try:
        await asyncio.wait_for(client.socket.close(code=code), 1)
    except Exception:
        pass


def _in_background(work):
    """Python may throw away a task that nobody holds before it is done."""
    task = asyncio.ensure_future(work)
    _small_tasks.add(task)
    task.add_done_callback(_small_tasks.discard)


def _call(function, *args):
    if _loop and not _loop.is_closed():
        _loop.call_soon_threadsafe(function, *args)


def publish(session_id: int):
    """Tell every open screen of this lecture that something changed. Safe from any thread."""
    def mark():
        if session_id in _rooms:
            _rooms[session_id].dirty.set()
    _call(mark)


def tell(session_id: int, email: str, message: dict):
    """What one person did on one screen (a vote, "I'm lost"), for that person's other open screens. Nobody else gets it."""
    text = json.dumps(message)

    async def send(client):
        try:
            await asyncio.wait_for(client.send(text), SEND_TIMEOUT)
        except Exception:
            await drop(client, session_id, 1011)

    def spread():
        room = _rooms.get(session_id)
        for client in list(room.clients) if room else []:
            if client.email == email:
                _in_background(send(client))
    _call(spread)


def kick(email: str, session_ids=None, login_id: str | None = None):
    """Close live screens after a sign-out (login_id) or a removal from a course (session_ids)."""
    def close():
        for session_id, room in list(_rooms.items()):
            if session_ids is not None and session_id not in session_ids:
                continue
            for client in list(room.clients):
                if client.email == email and (login_id is None or client.login_id == login_id):
                    _in_background(drop(client, session_id, 4401 if login_id else 4403))
    _call(close)
