"""python manage.py demo: a ready-made course that never opens the user's own data."""
import os
import socket
import subprocess
import sys
import time

import httpx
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
            assert {topic["label"] for topic in plan} == {"Slide 3: What if I go offline?",
                                                          "Does the phone get every missed slide?"}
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
