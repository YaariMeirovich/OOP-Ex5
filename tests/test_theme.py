"""The look can be switched in both directions while the server runs, and nothing else changes."""
import subprocess
import sys

from backend.core import models, theme
from conftest import ROOT


def switch(name):
    done = subprocess.run([sys.executable, "manage.py", "theme", *name], cwd=ROOT, capture_output=True, text=True)
    return done.returncode, done.stdout.strip()


def test_switch_both_ways_and_keep_data(app, lecturer, lecture, db):
    before = db.query(models.User).count(), db.query(models.Session).count()
    theme.CHOICE.unlink(missing_ok=True)
    future = app.get("/theme.css")
    assert future.headers["content-type"].startswith("text/css") and future.content == theme.FUTURE.read_bytes()
    for _ in range(2):  # running it again changes nothing
        assert switch(["classic"]) == (0, "Theme: classic")
        assert "{" not in app.get("/theme.css").text
    assert lecturer.get(f"/api/sessions/{lecture}/live-state").status_code == 200
    for _ in range(2):
        assert switch(["future"]) == (0, "Theme: future")
        assert app.get("/theme.css").content == future.content
    assert switch(["pink"])[0] != 0 and switch([]) == (0, "Theme: future")
    assert before == (db.query(models.User).count(), db.query(models.Session).count())


def test_every_page_loads_the_theme_last(app):
    for page in ("/", "/projector", "/mobile-photo"):
        html = app.get(page).text
        assert html.rindex("stylesheet") == html.index("stylesheet", html.index("/theme.css") - 40)
