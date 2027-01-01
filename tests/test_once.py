"""The same press sent twice (backend/core/once.py): saved once, and nobody gets the answer of somebody else."""
import time
from concurrent.futures import ThreadPoolExecutor

from backend.classroom import discussion
from backend.core import once


def ask(person, lecture, number, message="Why?"):
    return person.post(f"/api/sessions/{lecture}/forum", json={"message": message}, headers={"X-Try": number})


def questions(person, lecture):
    return [post["message"] for post in person.get(f"/api/sessions/{lecture}/forum").json()]


def test_a_try_is_saved_once_and_gets_the_same_answer(student, lecture):
    first, second = ask(student, lecture, "number-1"), ask(student, lecture, "number-1")
    assert first.status_code == second.status_code == 200 and first.content == second.content
    assert second.headers["content-type"] == "application/json" and "content-security-policy" in second.headers
    assert questions(student, lecture) == ["Why?"]
    ask(student, lecture, "number-2")
    student.post(f"/api/sessions/{lecture}/forum", json={"message": "Why?"})  # without a number nothing changes
    assert len(questions(student, lecture)) == 3


def test_a_try_that_comes_while_the_first_still_works_waits_for_it(student, lecture, monkeypatch):
    notify = discussion.notify
    monkeypatch.setattr(discussion, "notify", lambda *args, **more: (time.sleep(0.3), notify(*args, **more)))
    with ThreadPoolExecutor(4) as people:
        answers = list(people.map(lambda _: ask(student, lecture, "number-1"), range(4)))
    assert {answer.content for answer in answers} == {answers[0].content} and answers[0].status_code == 200
    assert questions(student, lecture) == ["Why?"]


def test_a_try_that_failed_is_done_again(student, lecture):
    assert ask(student, lecture, "number-1", message="").status_code == 422
    assert ask(student, lecture, "number-1").status_code == 200
    assert questions(student, lecture) == ["Why?"]


def test_two_people_never_share_a_try(student, student2, lecture):
    ask(student, lecture, "number-1", "Mine")
    ask(student2, lecture, "number-1", "Another")
    assert sorted(questions(student, lecture)) == ["Another", "Mine"]


def test_old_tries_are_forgotten(student, lecture, monkeypatch):
    ask(student, lecture, "number-1")
    monkeypatch.setattr(once, "KEEP_SECONDS", -1)
    ask(student, lecture, "number-2")
    assert len(once.tries.known) == 1
    monkeypatch.setattr(once, "MOST", 1)
    monkeypatch.setattr(once, "KEEP_SECONDS", 600)
    ask(student, lecture, "number-3")
    assert [name[2] for name in once.tries.known] == ["number-3"]
