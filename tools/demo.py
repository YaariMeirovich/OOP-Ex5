"""One-command demo: a ready-made course with fictional people, in a temporary folder.

    .venv\\Scripts\\python manage.py demo

Your own data is never opened: everything lives in a new temporary folder that is deleted when you
stop it with Ctrl+C.
Add --theme future or --theme classic for another look, --language he for the same course in Hebrew, or --port 8080 for another port.
Add --admin to open the admin portal too, with an invented administrator.
Add --with-students to try it alone: three invented students check in, mark slide 2 as not clear, vote and ask."""
import argparse
import os
import secrets
import socket
import tempfile
import threading
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COURSE = "CRS-101"
ADMIN = "admin@example.com"
STUDENTS = ["student@example.com", "student2@example.com", "student3@example.com"]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--theme", choices=("light", "future", "classic"), default="light", help="the look")
    parser.add_argument("--language", choices=("en", "he"), default="en", help="the language of the example, and of the page at the first visit")
    parser.add_argument("--with-students", action="store_true", help="three invented students react to the lecturer, to try the demo alone")
    parser.add_argument("--admin", action="store_true", help="also open the admin portal, for admin@example.com")
    parser.add_argument("--no-browser", action="store_true")
    options = parser.parse_args()
    if not 1024 <= options.port <= 65535:
        parser.error("choose a port from 1024 to 65535")
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", options.port)) == 0:
            parser.error(f"port {options.port} is in use. Try: --port {options.port + 1}")
    with tempfile.TemporaryDirectory(prefix="smartclass-demo-", ignore_cleanup_errors=True) as folder:
        os.environ.update(DEMO="1", DEMO_USE_SERVICES="", DEMO_LANGUAGE=options.language, PUBLIC_URL="", SMARTCLASS_DATA_DIR=folder,
                          SUPER_ADMIN_EMAIL=ADMIN if options.admin else "", SUPER_ADMIN_NAME="", ADMIN_MANAGED_ACCESS="",
                          JWT_SECRET=secrets.token_hex(32))
        os.chdir(ROOT)
        import uvicorn

        from backend.accounts import auth
        from backend.classroom import example
        from backend.core import database
        from backend.core.example_texts import TEXTS
        from backend.homework import example as homework
        import main as smartclass
        (Path(folder) / "theme.txt").write_text(options.theme, encoding="utf-8")
        print("Preparing a course with two finished lectures and one homework...", flush=True)
        database.create_tables()
        auth.init()
        example.prepare(database.SessionLocal, COURSE, TEXTS[options.language])
        homework.add(database.SessionLocal, COURSE, STUDENTS, TEXTS[options.language])
        address = f"http://127.0.0.1:{options.port}"  # not localhost: a sign-in here must not replace one on your own server
        print(f"\n  SmartClass Live demo: {address}\n\n"
              "  Lecturer   lecturer@example.com\n"
              "  Students   student@example.com, student2@example.com, student3@example.com\n"
              "             (use a private window or a second browser)\n"
              + (f"  Admin      {ADMIN}\n" if options.admin else "") + "\n"
              "  The code appears on the sign-in page. Everything is fictional and temporary.\n"
              "  Start: open the course and start a lecture.\n"
              "  Stop: Ctrl+C\n", flush=True)
        if not options.no_browser:
            threading.Timer(1.5, webbrowser.open, [address]).start()
        if options.with_students:
            from tools import demo_students
            print("  Three invented students are in class. Start a lecture, upload examples/demo.pdf and go to slide 2.\n", flush=True)
            threading.Thread(target=demo_students.run, args=(address, COURSE, STUDENTS), daemon=True).start()
        try:
            uvicorn.run(smartclass.app, host="127.0.0.1", port=options.port, log_level="warning")
        finally:
            database.engine.dispose()  # Windows deletes the folder only when the database is closed


if __name__ == "__main__":
    main()
