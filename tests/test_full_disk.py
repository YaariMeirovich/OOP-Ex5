"""A full disk: people are told what happened, and nothing is half saved."""
import errno
import functools

from sqlalchemy import event

from backend.classroom import media
from backend.core import database
from backend.services import uploads
from conftest import COURSE


def test_a_full_disk_says_so_and_nothing_is_half_saved(lecturer, student, lecture):
    """Reading goes on, and saving works again as soon as there is space."""
    def pages(most):
        return lambda connection, *_: connection.execute(f"PRAGMA max_page_count={most}").fetchall()
    ask = functools.partial(student.post, f"/api/sessions/{lecture}/forum", json={"message": "why? " * 500})
    full, roomy = pages(1), pages(2**30)  # SQLite never goes under the size of today, so 1 = no more space
    event.listen(database.engine, "checkout", full)
    try:
        answers = [ask()]
        while answers[-1].status_code == 200 and len(answers) < 1000:  # tests before this one leave free space inside the file
            answers.append(ask())
        assert answers[-1].status_code == 507 and answers[-1].json()["detail"]["code"] == "NO_SPACE"
        saved = sum(answer.status_code == 200 for answer in answers)
        assert len(lecturer.get(f"/api/sessions/{lecture}/forum").json()) == saved
    finally:
        event.remove(database.engine, "checkout", full)
        event.listen(database.engine, "checkout", roomy)
    try:
        assert ask().status_code == 200
    finally:
        event.remove(database.engine, "checkout", roomy)


def test_a_file_that_does_not_fit_on_the_disk_says_so(lecturer, student, monkeypatch):
    work = lecturer.post(f"/api/courses/{COURSE}/assignments", data={"title": "Ex", "description": "x", "due_date": "2099-01-01"})

    def no_space(*_, **__):
        raise OSError(errno.ENOSPC, "No space left on device")
    monkeypatch.setattr(uploads.shutil, "copyfileobj", no_space)
    answer = student.post(f"/api/assignments/{work.json()['assignment_id']}/submissions", files={"file": ("a.py", b"print(1)")})
    assert answer.status_code == 507 and answer.json()["detail"]["code"] == "NO_SPACE"


def test_slides_that_do_not_fit_are_not_called_a_broken_deck(lecturer, lecture, monkeypatch):
    def no_space(*_, **__):
        raise OSError(errno.ENOSPC, "No space left on device")
    monkeypatch.setattr(media.pdf, "PdfDocument", no_space)
    answer = lecturer.post(f"/api/sessions/{lecture}/slides", files={"file": ("a.pdf", b"%PDF-1.4")})
    assert answer.status_code == 507 and answer.json()["detail"]["code"] == "NO_SPACE"
