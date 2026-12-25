"""Three invented students for whoever tries the demo alone: python manage.py demo --with-students

They do what a class could do, a moment after the lecturer, through the same API and WebSocket as a phone:
check in, press "I'm lost" on slide 2, vote (first one of three is right, two when the same question returns in another class,
and everybody in a second vote), finish a task,
and ask after class to go over the slide. The program knows the correct answer from the database of the demo,
so a good second vote shows how the page looks and says nothing about learning."""
import asyncio
import json
import time

import httpx
import websockets
from starlette.responses import Response

from backend.accounts import auth
from backend.classroom import attendance
from backend.core import database, models

HARD_SLIDE = 2
STEP = 0.8  # seconds between two students, so the numbers grow on the screen


def cookie_of(email: str) -> str:
    """Signs in without a code, so the visitor can still ask for one for the same student."""
    with database.SessionLocal() as db:
        answer = Response()
        auth.open_session(db.query(models.User).filter_by(email=email).one(), answer, db)
        return answer.headers["set-cookie"].split(";")[0]


def choice(poll_id: int, number: int, order: int, options: int) -> int:
    with database.SessionLocal() as db:
        poll = db.get(models.Poll, poll_id)
        right = poll.correct_option
        known = db.query(models.Poll).filter(models.Poll.question == poll.question, models.Poll.id < poll_id).first()
    if right is None:
        return order % options
    return right if number == 2 or order == 2 or (known and order) else (right + 1) % options


class Student:
    def __init__(self, address: str, email: str, order: int):
        self.address, self.order, self.done, self.tasks = address, order, set(), set()
        self.headers = {"Cookie": cookie_of(email)}

    def once(self, thing: tuple, method: str, path: str, body=dict):
        """Does each thing one time, a moment later. After a refusal, for example because the slide changed, it may try again."""
        if thing in self.done:
            return
        self.done.add(thing)

        async def act():
            await asyncio.sleep(1 + self.order * STEP)
            try:
                (await self.http.request(method, f"/api{path}", json=body() or None)).raise_for_status()
            except httpx.HTTPError:
                self.done.discard(thing)
        task = asyncio.ensure_future(act())
        self.tasks.add(task)  # asyncio keeps no strong reference
        task.add_done_callback(lambda finished: (self.tasks.discard(finished), finished.exception()))

    async def follow(self, lecture: int):
        path = f"/sessions/{lecture}"
        self.once(("check in", lecture), "POST", "/attendance/scan", lambda: {
            "session_id": lecture, "qr_code": attendance.qr_at(lecture, int(time.time() // attendance.QR_SECONDS))})
        async with websockets.connect(f"{self.address.replace('http', 'ws', 1)}/ws{path}", additional_headers=self.headers) as phone:
            async for text in phone:
                state = json.loads(text)
                if state["type"] == "state" and not state["is_active"]:
                    break
                if state["type"] == "state":
                    self.react(lecture, state)
        if ("lost", lecture) in self.done:
            self.once(("ask", lecture), "PUT", f"{path}/another-look/{HARD_SLIDE}/ask")

    def react(self, lecture: int, state: dict):
        if state["slide_count"] and state["slide"] == HARD_SLIDE:
            self.once(("lost", lecture), "POST", f"/sessions/{lecture}/lost", lambda: {"lost": True, "slide": HARD_SLIDE})
        for poll in state["polls"]:
            if poll["is_active"] and poll.get("pause") != "now":
                number = poll["round"]
                option = choice(poll["poll_id"], number, self.order, len(poll["options"]))
                self.once(("vote", poll["poll_id"], number), "POST", f"/polls/{poll['poll_id']}/vote",
                          lambda poll_round=number, option=option: {"option": option, "round": poll_round, "chosen": True})
        part = state.get("part")
        if part and part["kind"] == "task":
            self.once(("task", part["id"]), "POST", f"/parts/{part['id']}/signal", lambda: {"state": "done"})

    async def come_to_class(self, course: str):
        async with httpx.AsyncClient(base_url=self.address, headers=self.headers, timeout=10) as self.http:
            while True:
                try:
                    answer = await self.http.get(f"/api/courses/{course}/sessions")
                    lectures = answer.raise_for_status().json()
                    live = next((lecture["id"] for lecture in lectures if lecture["is_active"]), None)
                    if live:
                        await self.follow(live)
                except (httpx.HTTPError, OSError, websockets.WebSocketException):
                    pass  # the server starts or stops, or the lecturer removed this student: try again
                await asyncio.sleep(1.5)


def run(address: str, course: str, emails: list[str]):
    async def everybody():
        await asyncio.gather(*(Student(address, email, order).come_to_class(course) for order, email in enumerate(emails)))
    asyncio.run(everybody())
