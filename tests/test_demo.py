"""python manage.py demo: a ready-made course that never opens the user's own data."""
import json
import os
import socket
import subprocess
import sys
import time

import httpx
from websockets.sync.client import connect
from conftest import ROOT


def test_demo_is_ready_and_leaves_own_data_alone(tmp_path, monkeypatch):
    monkeypatch.undo()  # this test talks to a real server on this computer
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    env = {**os.environ, "SMARTCLASS_DATA_DIR": str(tmp_path / "own"), "TEMP": str(tmp_path), "TMPDIR": str(tmp_path)}
    process = subprocess.Popen([sys.executable, "manage.py", "demo", "--no-browser", "--port", str(port)], cwd=ROOT, env=env,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{port}/api") as lecturer:
            for _ in range(200):
                try:
                    lecturer.get("/health")
                    break
                except httpx.HTTPError:
                    time.sleep(0.1)
            email = "lecturer@example.com"  # no wait, although the preparation just signed in as the same person
            code = lecturer.post("/auth/request-otp", json={"email": email}).json()["demo_code"]
            assert lecturer.post("/auth/verify-otp", json={"email": email, "code": code}).status_code == 200
            plan = lecturer.get("/courses/CRS-101/next-class").json()["plan"]
            assert {topic["label"] for topic in plan} == {"Slide 3: What if the stack is empty?",
                                                          "When is a stack better than a list?"}
            # The homework is invented and says so. Its approved versions can be compared, and no AI text is made up.
            homework = lecturer.get("/courses/CRS-101/assignments").json()[0]
            assert homework["title"].startswith("Example homework (invented)")
            work = lecturer.get(f"/assignments/{homework['id']}/submissions").json()
            assert [s["final_grade_approved"] for s in work].count(True) == 2 and not any(s["llm_review"] for s in work)
            corrected = next(s for s in work if s["previous"])
            compared = lecturer.get(f"/submissions/{corrected['id']}/compare").json()
            assert (compared["old"]["grade"], compared["new"]["grade"]) == ("75", "95")
            assert ["+", "    def peek(self):"] in compared["diff"]["lines"]
        assert not (tmp_path / "own").exists()
    finally:
        process.kill()
        process.wait()


def test_demo_in_hebrew(tmp_path, monkeypatch):
    monkeypatch.undo()
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    env = {**os.environ, "TEMP": str(tmp_path), "TMPDIR": str(tmp_path)}
    process = subprocess.Popen([sys.executable, "manage.py", "demo", "--no-browser", "--language", "he", "--port", str(port)], cwd=ROOT,
                               env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{port}") as lecturer:
            for _ in range(200):
                try:
                    page = lecturer.get("/").text
                    break
                except httpx.HTTPError:
                    time.sleep(0.1)
            assert 'data-first-language="he"' in page
            email = "lecturer@example.com"
            code = lecturer.post("/api/auth/request-otp", json={"email": email}).json()["demo_code"]
            lecturer.post("/api/auth/verify-otp", json={"email": email, "code": code})
            assert lecturer.get("/api/courses").json()[0]["title"] == "מבוא למדעי המחשב"
            assert lecturer.get("/api/courses/CRS-101/assignments").json()[0]["title"] == "מטלה לדוגמה (מומצאת): מחסנית"
    finally:
        process.kill()
        process.wait()


def test_the_invented_students_let_one_person_show_the_whole_story(tmp_path, monkeypatch):
    """--with-students: they check in, are lost on slide 2, vote twice, and ask to go over the slide after class."""
    monkeypatch.undo()
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    env = {**os.environ, "TEMP": str(tmp_path), "TMPDIR": str(tmp_path)}
    process = subprocess.Popen([sys.executable, "manage.py", "demo", "--no-browser", "--with-students", "--port", str(port)], cwd=ROOT,
                               env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def until(ready):
        for _ in range(150):
            try:
                if found := ready():
                    return found
            except httpx.HTTPError:
                pass  # the server is still starting
            time.sleep(0.1)
        raise AssertionError("The invented students did not do it")
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{port}/api") as lecturer:
            until(lambda: lecturer.get("/health").is_success)
            email = "lecturer@example.com"
            code = lecturer.post("/auth/request-otp", json={"email": email}).json()["demo_code"]
            lecturer.post("/auth/verify-otp", json={"email": email, "code": code})
            lecture = f"/sessions/{lecturer.post('/sessions/start', json={'course_id': 'CRS-101'}).json()['session_id']}"
            deck = (ROOT / "examples/demo.pdf").read_bytes()
            assert lecturer.post(f"{lecture}/slides", files={"file": ("demo.pdf", deck, "application/pdf")}).is_success
            until(lambda: lecturer.get(f"{lecture}/live-state").json()["checked_in_count"] == 3)
            assert lecturer.post(f"{lecture}/slide", json={"slide": 2}).is_success
            cookie = "; ".join(f"{name}={value}" for name, value in lecturer.cookies.items())
            with connect(f"ws://127.0.0.1:{port}/ws{lecture}", additional_headers={"Cookie": cookie}) as screen:
                while json.loads(screen.recv(timeout=15)).get("lost_count") != 3:
                    pass
            check = lecturer.post(f"{lecture}/check", json={"slide": 2, "question": "Which item leaves first?",
                                                            "options": ["The first one in", "The last one in"], "correct_option": 1}).json()["poll_id"]

            def votes():
                poll = next(poll for poll in lecturer.get(f"{lecture}/polls").json() if poll["poll_id"] == check)
                return poll if poll["total_votes"] == 3 else None
            until(votes)
            assert lecturer.post(f"/checks/{check}/explain").is_success
            assert lecturer.post(f"/polls/{check}/revote").is_success
            until(votes)
            result = lecturer.post(f"/polls/{check}/close").json()
            assert result["is_active"] is False
            assert lecturer.post(f"{lecture}/close", json={"approve_mismatch": True}).is_success
            asked = until(lambda: [topic for topic in lecturer.get("/courses/CRS-101/next-class").json()["suggestions"]
                                   if (topic["evidence"] or {}).get("asked") == 3])
            assert asked[0]["label"] == "Slide 2: Which item leaves first?"
    finally:
        process.kill()
        process.wait()
