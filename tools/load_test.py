"""One lecture with a full class, over real HTTP and WebSockets.

Starts its own server on a free port with a temporary database, signs every student in through the real
one-time-code API and keeps one WebSocket per student open. Exits with an error if anything is lost.
Server and clients share one computer, so this checks correctness under load, not classroom Wi-Fi.
"""
import argparse
import asyncio
import csv
import json
import math
import os
import platform
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from statistics import median

import httpx
from websockets.asyncio.client import connect

ROOT = Path(__file__).resolve().parents[1]
LECTURER, COURSE = "lecturer@example.com", "CRS-LOAD"
WAIT = 30
# NFR-2 in docs/project/srs.md: 95 of 100 phones are up to date within this time, in milliseconds.
LIMITS = {"Slide change": 500, "Poll appears": 500, "QR check-in: request": 2000}


class Student:
    """One phone: its own login cookie, WebSocket and the last state it received."""

    def __init__(self, email: str):
        self.email, self.cookie, self.state, self.me = email, "", None, None
        self.changed = asyncio.Event()

    async def listen(self, address: str, session_id: int):
        async with connect(f"ws://{address}/ws/sessions/{session_id}", origin=f"http://{address}", proxy=None,
                           additional_headers={"Cookie": self.cookie}) as ws:
            async for raw in ws:
                message = json.loads(raw)
                if message["type"] == "me":
                    self.me = message
                elif message["type"] == "state":  # "lost" and "votes" are short answers to one student, not a screen
                    self.state = message
                    self.changed.set()
        raise RuntimeError(f"{self.email} was disconnected (code {ws.close_code})")

    async def until(self, condition, start: float) -> float:
        """Milliseconds from start until the phone shows the expected state."""
        while not (self.state and condition(self.state)):
            self.changed.clear()
            await self.changed.wait()
        return (time.perf_counter() - start) * 1000


def report(name: str, times: list[float]):
    ordered = sorted(times)
    p95 = ordered[math.ceil(0.95 * len(ordered)) - 1]
    print(f"{name:<42}{len(ordered):>4}  median {median(ordered):7.1f}  p95 {p95:7.1f}  max {ordered[-1]:7.1f} ms",
          flush=True)
    if p95 > LIMITS.get(name, math.inf):
        raise RuntimeError(f"{name} is too slow: {p95:.0f} ms, the limit is {LIMITS[name]} ms")


async def everyone(name: str, tasks):
    """All must finish in time; a missing message is a failure, never a smaller sample."""
    async with asyncio.timeout(WAIT):
        times = await asyncio.gather(*tasks)
    report(name, times)


async def sign_in(client: httpx.AsyncClient, email: str) -> str:
    code = (await client.post("/api/auth/request-otp", json={"email": email})).raise_for_status().json()["demo_code"]
    reply = (await client.post("/api/auth/verify-otp", json={"email": email, "code": code})).raise_for_status()
    return f"session={reply.cookies['session']}"


async def server_ready(client: httpx.AsyncClient, server: subprocess.Popen):
    for _ in range(300):
        if server.poll() is not None:
            raise RuntimeError("The server stopped before the test")
        try:
            if (await client.get("/api/health")).status_code == 200:
                return
        except httpx.TransportError:
            pass
        await asyncio.sleep(0.1)
    raise TimeoutError("The server did not start")


async def scenario(server: subprocess.Popen, address: str, students: list[Student]):
    total = len(students)
    limits = httpx.Limits(max_connections=None, max_keepalive_connections=total + 10)
    async with httpx.AsyncClient(base_url=f"http://{address}", trust_env=False, timeout=WAIT, limits=limits) as http:
        await server_ready(http, server)

        async def post(cookie: str, path: str, **options) -> tuple[dict, float]:
            start = time.perf_counter()
            reply = await http.post(path, headers={"Cookie": cookie}, **options)
            if reply.status_code != 200:
                raise RuntimeError(f"{path} answered {reply.status_code}: {reply.text[:200]}")
            return reply.json(), (time.perf_counter() - start) * 1000

        teacher = await sign_in(http, LECTURER)
        slots = asyncio.Semaphore(10)

        async def enter(student: Student):
            async with slots:
                student.cookie = await sign_in(http, student.email)
        await asyncio.gather(*map(enter, students))
        http.cookies.clear()  # every request below names its own login
        print(f"{total} students signed in with one-time codes", flush=True)

        session_id = (await post(teacher, "/api/sessions/start", json={"course_id": COURSE}))[0]["session_id"]
        lecture = f"/api/sessions/{session_id}"
        with open(ROOT / "examples" / "demo.pdf", "rb") as deck:
            await post(teacher, f"{lecture}/slides", files={"file": ("demo.pdf", deck.read())})

        async def votes(name: str, poll: int, number: int, option):
            """All vote in the same moment; every phone must then show every vote."""
            start = time.perf_counter()

            def counted(state):
                view = state["polls"][0]
                assert view["results"] is None and view["correct_option"] is None, "Open results reached a student"
                return view["round"] == number and view["total_votes"] == total
            seen = asyncio.gather(*(s.until(counted, start) for s in students))
            sent = asyncio.gather(*(post(s.cookie, f"/api/polls/{poll}/vote", json={"option": option(index)})
                                    for index, s in enumerate(students)))
            async with asyncio.timeout(WAIT):
                replies, times = await sent, await seen
            report(f"{name}: request", [duration for _, duration in replies])
            report(f"{name}: all {total} votes on every phone", times)

        async def run():
            start = time.perf_counter()
            await everyone("Joined, first state", [s.until(lambda state: True, start) for s in students])

            start = time.perf_counter()
            await asyncio.gather(post(teacher, f"{lecture}/slide", json={"slide": 2}), everyone(
                "Slide change", [s.until(lambda state: state["slide"] == 2, start) for s in students]))

            start = time.perf_counter()
            (created, _), _ = await asyncio.gather(
                post(teacher, f"{lecture}/polls", json={"question": "Which structure is FIFO?", "is_concept": True,
                                                        "options": ["Queue", "Stack"], "correct_option": 0}),
                everyone("Poll appears", [s.until(lambda state: state["polls"], start) for s in students]))
            poll = created["poll_id"]
            await votes("Vote 1", poll, 1, lambda index: index % 2)

            start = time.perf_counter()
            await asyncio.gather(post(teacher, f"/api/polls/{poll}/revote"), everyone(
                "Second round opens", [s.until(lambda state: state["polls"][0]["round"] == 2, start)
                                       for s in students]))
            await votes("Vote 2", poll, 2, lambda index: 0)

            start = time.perf_counter()
            await asyncio.gather(post(teacher, f"/api/polls/{poll}/close"), everyone(
                "Results revealed", [s.until(lambda state: not state["polls"][0]["is_active"], start)
                                     for s in students]))
            expected = [[total, 0], [total - total // 2, total // 2]]
            for student in students:
                view = student.state["polls"][0]
                if [view["results"], view["first_results"]] != expected:
                    raise RuntimeError(f"Votes lost: {view}")

            code = (await http.get(f"{lecture}/qr", headers={"Cookie": teacher})).raise_for_status().json()["qr_code"]
            replies = await asyncio.gather(*(post(s.cookie, "/api/attendance/scan", json={
                "session_id": session_id, "qr_code": code}) for s in students))
            report("QR check-in: request", [duration for _, duration in replies])
            state = (await http.get(f"{lecture}/live-state", headers={"Cookie": teacher})).raise_for_status().json()
            if {s["email"] for s in state["students"]} != {s.email for s in students}:
                raise RuntimeError(f"Check-ins lost: {state['checked_in_count']} of {total}")

        async def connected(action):
            """Runs the action with all sockets open. One early disconnect fails the test."""
            listeners = [asyncio.create_task(s.listen(address, session_id)) for s in students]
            work = asyncio.create_task(action())
            try:
                await asyncio.wait([work, *listeners], return_when=asyncio.FIRST_COMPLETED)
                for listener in listeners:
                    if listener.done():
                        listener.result()
                await work
            finally:
                for task in (work, *listeners):
                    task.cancel()
                await asyncio.gather(work, *listeners, return_exceptions=True)

        await connected(run)
        for student in students:
            student.state = student.me = None

        async def rejoin():
            start = time.perf_counter()
            await everyone("Reconnected with the current state", [s.until(
                lambda state: state["slide"] == 2 and state["polls"][0]["total_votes"] == total, start)
                for s in students])
            if not all(s.me["checked_in"] for s in students):
                raise RuntimeError("A check-in was forgotten after reconnecting")
        await connected(rejoin)
        print(f"PASS: no lost message, vote or check-in for {total} students", flush=True)


def main(total: int):
    print(f"{total} students, one worker, server and clients on this computer "
          f"({platform.system()}, Python {platform.python_version()}, {os.cpu_count()} logical CPUs)")
    with tempfile.TemporaryDirectory(prefix="smartclass-load-", ignore_cleanup_errors=True) as folder:
        roster = Path(folder) / "roster.csv"
        students = [Student(f"load{number}@example.com") for number in range(1, total + 1)]
        with roster.open("w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(["email", "name", "course_id", "course_title", "role"])
            writer.writerow([LECTURER, "Dana Lecturer", COURSE, "Load test", "lecturer"])
            writer.writerows([s.email, f"Student {n}", COURSE, "Load test", "student"]
                             for n, s in enumerate(students, 1))
        env = {**os.environ, "DEMO": "1", "SMARTCLASS_DATA_DIR": str(Path(folder) / "data"),
               "JWT_SECRET": secrets.token_hex(32)}
        env.pop("PUBLIC_URL", None)
        subprocess.run([sys.executable, "manage.py", "roster", str(roster)], cwd=ROOT, env=env, check=True)
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        server = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port",
                                   str(port), "--log-level", "warning"], cwd=ROOT, env=env)
        try:
            asyncio.run(scenario(server, f"127.0.0.1:{port}", students))
        finally:
            server.terminate()
            server.wait(timeout=10)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--students", type=int, default=100)
    arguments = parser.parse_args()
    if not 2 <= arguments.students <= 200:
        parser.error("Use between 2 and 200 students")
    try:
        main(arguments.students)
    except Exception as error:
        print(f"FAIL: {type(error).__name__}: {error}", file=sys.stderr)
        sys.exit(1)
