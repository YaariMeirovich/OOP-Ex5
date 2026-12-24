"""One-command demo: a ready-made course with fictional people, in a temporary folder.

    .venv\\Scripts\\python manage.py demo

Your own data is never opened: everything lives in a new temporary folder that is deleted when you
stop it with Ctrl+C.
Add --theme future or --theme classic for another look, or --port 8080 for another port."""
import argparse
import os
import secrets
import socket
import tempfile
import threading
import warnings
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COURSE = "CRS-101"
STUDENTS = ("student", "student2", "student3")


def prepare(app, auth):
    """Use the app like people would, so the demo starts after a first lecture."""
    warnings.filterwarnings("ignore", message="Using `httpx` with")  # a note for developers
    from fastapi.testclient import TestClient

    def call(client, method, path, **data):
        answer = client.request(method, "/api" + path, **data)
        if not answer.is_success:
            raise RuntimeError(f"{method} {path}: {answer.status_code} {answer.text}")
        return answer.json()

    def sign_in(name):
        client, email = TestClient(app), f"{name}@example.com"
        code = call(client, "POST", "/auth/request-otp", json={"email": email})["demo_code"]
        call(client, "POST", "/auth/verify-otp", json={"email": email, "code": code})
        return client

    with TestClient(app):
        lecturer, students = sign_in("lecturer"), [sign_in(name) for name in STUDENTS]
        lecture = call(lecturer, "POST", "/sessions/start", json={"course_id": COURSE})["session_id"]
        here = f"/sessions/{lecture}"
        call(lecturer, "PATCH", here, json={"title": "Live updates"})
        deck = (ROOT / "examples" / "demo.pdf").read_bytes()
        call(lecturer, "POST", here + "/slides", files={"file": ("demo.pdf", deck, "application/pdf")})
        for slide in (2, 3):
            call(lecturer, "POST", here + "/slide", json={"slide": slide})
        for student in students:
            call(student, "POST", here + "/lost", json={"lost": True, "slide": 3})
        call(students[0], "POST", here + "/forum", json={"message": "Does the phone get every missed slide?", "slide": 3})
        poll = call(lecturer, "POST", here + "/polls", json={
            "question": "Who decides which slide the class sees?", "options": ["Each phone", "The lecturer's screen"],
            "is_concept": True, "correct_option": 1})["poll_id"]
        for student, option in zip(students, (0, 1, 1)):
            call(student, "POST", f"/polls/{poll}/vote", json={"option": option})
        call(lecturer, "POST", f"/polls/{poll}/close")
        call(lecturer, "PATCH", f"/polls/{poll}/practice", json={
            "in_practice": True, "correct_option": 1, "explanation": "Every phone follows the lecturer's slide."})
        call(lecturer, "POST", here + "/close", json={})
        for topic in call(lecturer, "GET", f"/courses/{COURSE}/next-class")["suggestions"]:
            if topic["kind"] in ("lost", "question"):
                call(lecturer, "POST", f"/courses/{COURSE}/plan",
                     json={name: topic[name] for name in ("kind", "source_id", "label")})
    auth._requests.clear()  # nobody waits a minute for the first code
    auth._last_code.clear()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--theme", choices=("light", "future", "classic"), default="light", help="the look")
    parser.add_argument("--no-browser", action="store_true")
    options = parser.parse_args()
    if not 1024 <= options.port <= 65535:
        parser.error("choose a port from 1024 to 65535")
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", options.port)) == 0:
            parser.error(f"port {options.port} is in use. Try: --port {options.port + 1}")
    with tempfile.TemporaryDirectory(prefix="smartclass-demo-", ignore_cleanup_errors=True) as folder:
        os.environ.update(DEMO="1", DEMO_USE_SERVICES="", PUBLIC_URL="", SMARTCLASS_DATA_DIR=folder,
                          JWT_SECRET=secrets.token_hex(32))
        os.chdir(ROOT)
        import uvicorn

        from backend.accounts import auth
        from backend.core import database
        import main as smartclass
        (Path(folder) / "theme.txt").write_text(options.theme, encoding="utf-8")
        print("Preparing a course with one finished lecture...", flush=True)
        prepare(smartclass.app, auth)
        address = f"http://127.0.0.1:{options.port}"  # not localhost: a sign-in here must not replace one on your own server
        print(f"\n  SmartClass Live demo: {address}\n\n"
              "  Lecturer   lecturer@example.com\n"
              "  Students   student@example.com, student2@example.com, student3@example.com\n"
              "             (use a private window or a second browser)\n\n"
              "  The code appears on the sign-in page. Everything is fictional and temporary.\n"
              "  Start: open the course. Its plan already holds what the class found hard.\n"
              "  Stop: Ctrl+C\n", flush=True)
        if not options.no_browser:
            threading.Timer(1.5, webbrowser.open, [address]).start()
        try:
            uvicorn.run(smartclass.app, host="127.0.0.1", port=options.port, log_level="warning")
        finally:
            database.engine.dispose()  # Windows deletes the folder only when the database is closed


if __name__ == "__main__":
    main()
