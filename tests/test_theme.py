"""The look can be switched in both directions while the server runs, and nothing else changes."""
import subprocess
import sys

from backend.core import models, theme
from conftest import ROOT


def switch(name):
    done = subprocess.run([sys.executable, "manage.py", "theme", *name], cwd=ROOT, capture_output=True, text=True)
    return done.returncode, done.stdout.strip()


def test_switch_between_all_looks_and_keep_data(app, lecturer, lecture, db):
    before = db.query(models.User).count(), db.query(models.Session).count()
    theme.CHOICE.unlink(missing_ok=True)
    assert app.get("/theme.css").content == (theme.FOLDER / "light.css").read_bytes()  # the default
    for name in ("future", "classic", "classic", "light"):  # running it again changes nothing
        assert switch([name]) == (0, f"Theme: {name}")
        answer = app.get("/theme.css")
        assert answer.headers["content-type"].startswith("text/css")
        if name == "classic":
            assert "{" not in answer.text
        else:
            assert answer.content == (theme.FOLDER / f"{name}.css").read_bytes()
        assert lecturer.get(f"/api/sessions/{lecture}/live-state").status_code == 200
    assert switch(["pink"])[0] != 0 and switch([]) == (0, "Theme: light")
    assert before == (db.query(models.User).count(), db.query(models.Session).count())


def test_every_page_loads_the_theme_last(app):
    for page in ("/", "/projector", "/mobile-photo"):
        html = app.get(page).text
        assert html.rindex("stylesheet") == html.index("stylesheet", html.index("/theme.css") - 40)
