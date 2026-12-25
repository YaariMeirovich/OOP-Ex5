"""Worth another look: the student's own unclear slides after class, and what the student decides about each."""
import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from conftest import COURSE, STUDENT

from backend.classroom import example, live
from backend.core import config, models
from backend.core.database import SessionLocal
from test_attendance import error_code

DECK = (config.EXAMPLES / "demo.pdf").read_bytes()
LIST = f"/api/courses/{COURSE}/another-look"


@pytest.fixture
def slides(lecturer, lecture):
    assert lecturer.post(f"/api/sessions/{lecture}/slides", files={"file": ("d.pdf", DECK, "application/pdf")}).status_code == 200
    return lecture


def ask(lecturer, lecture, slide=None, votes=(), again=(), correct=1, close=True, **extra):
    """A concept question on a slide. votes and again are (student, option) of the first and the second round."""
    if slide:
        assert lecturer.post(f"/api/sessions/{lecture}/slide", json={"slide": slide}).status_code == 200
    poll = lecturer.post(f"/api/sessions/{lecture}/polls", json={
        "question": f"Q{slide}", "options": ["red", "green", "blue"], "is_concept": True, "correct_option": correct, **extra}).json()["poll_id"]
    for number, answers in enumerate((votes, again)):
        if number and again:
            assert lecturer.post(f"/api/polls/{poll}/revote").status_code == 200
        for person, option in answers:
            assert person.post(f"/api/polls/{poll}/vote", json={"option": option}).status_code == 200
    if close:
        assert lecturer.post(f"/api/polls/{poll}/close").status_code == 200
    return poll


def end(lecturer, lecture):
    assert lecturer.post(f"/api/sessions/{lecture}/close", json={"approve_mismatch": True}).status_code == 200


def mark(person, lecture, slide, on=True, version=0):
    return person.put(f"/api/sessions/{lecture}/notes/{slide}", json={"text": "", "bookmark": on, "version": version}).json()


def items(person):
    return {(lecture["session_id"], item["slide"]): item for lecture in person.get(LIST).json()["lectures"] for item in lecture["items"]}


def decide(person, lecture, slide, action="clear", version=None):
    version = version or items(person)[lecture, slide]["version"]
    return person.put(f"/api/sessions/{lecture}/another-look/{slide}", json={"action": action, "version": version})


# ---- What is in the list ----
def test_only_the_last_wrong_vote_of_a_finished_lecture(lecturer, student, student2, slides):
    wrong = ask(lecturer, slides, 1, [(student, 0)])
    ask(lecturer, slides, 2, [(student, 0)], [(student, 1)])  # corrected in the second vote
    worse = ask(lecturer, slides, 3, [(student, 1)], [(student, 2)])
    during = student.get(LIST).json()
    assert during["lectures"] == [] and during["live"] == [slides] and not during["had_items"]
    end(lecturer, slides)
    mine = items(student)
    assert {key: (item["reasons"], item["questions"]) for key, item in mine.items()} == {
        (slides, 1): (["vote"], [wrong]), (slides, 3): (["vote"], [worse])}
    assert student.get(LIST).json()["lectures"][0]["names"][2] == "What if the stack is empty?"
    assert items(student2) == {} and not student2.get(LIST).json()["had_items"]


def test_a_first_wrong_vote_counts_when_there_was_no_second_one(lecturer, student, student2, slides):
    ask(lecturer, slides, 1, [(student, 0), (student2, 0)], [(student2, 1)])
    end(lecturer, slides)
    assert list(items(student)) == [(slides, 1)] and items(student2) == {}


def test_a_question_that_was_open_when_the_lecture_ended_and_one_without_an_answer(lecturer, student, slides):
    ask(lecturer, slides, 1, [(student, 0)], correct=None)
    ask(lecturer, slides, 2, [(student, 0)], close=False)
    end(lecturer, slides)
    assert list(items(student)) == [(slides, 2)]  # the end of the lecture closed it; nothing is known about the other


def test_all_reasons_of_one_slide_stand_together(lecturer, student, slides):
    poll = ask(lecturer, slides, 2, [(student, 0)])
    lecturer.patch(f"/api/polls/{poll}/practice", json={"in_practice": True, "explanation": "BECAUSE"})
    end(lecturer, slides)
    mark(student, slides, 2)
    assert items(student)[slides, 2]["reasons"] == ["bookmark", "vote"]
    student.post(f"/api/practice/{poll}/answer", json={"option": 0})
    assert items(student)[slides, 2]["reasons"] == ["bookmark", "practice", "vote"]
    assert "BECAUSE" not in student.get(LIST).text
    student.post(f"/api/practice/{poll}/answer", json={"option": 1})
    assert items(student)[slides, 2]["reasons"] == ["bookmark", "vote"]


def test_a_bookmark_offers_the_question_of_its_slide(lecturer, student, slides):
    poll = ask(lecturer, slides, 1, [(student, 1)])
    end(lecturer, slides)
    mark(student, slides, 1), mark(student, slides, 3)
    assert {key[1]: item["questions"] for key, item in items(student).items()} == {1: [poll], 3: []}


def test_a_question_of_a_slide_check_is_listed(lecturer, student, student2, sign_in, slides):
    for memory in (live._lost, live._ready, live._resets):
        memory.clear()
    group = [student, student2, sign_in("student3@example.com")]
    for person in group:
        person.post(f"/api/sessions/{slides}/lost", json={"lost": True})
    poll = lecturer.post(f"/api/sessions/{slides}/check", json={"slide": 1, "question": "Which?", "options": ["a", "b"], "correct_option": 1}).json()["poll_id"]
    student.post(f"/api/polls/{poll}/vote", json={"option": 0})
    end(lecturer, slides)
    assert items(student)[slides, 1]["questions"] == [poll]
    # The other two only pressed "I'm lost". The server does not know that, so it lists nothing and names no reason.
    assert items(student2) == {} and "lost" not in student2.get(LIST).text


def test_a_lecture_without_slides(lecturer, student, lecture):
    poll = ask(lecturer, lecture, None, [(student, 0)])
    end(lecturer, lecture)
    assert items(student)[lecture, 0]["questions"] == [poll] and "null" not in json.dumps(items(student)[lecture, 0])
    assert decide(student, lecture, 0).status_code == 200 and items(student) == {}


def test_the_list_is_private(lecturer, student, student2, outsider, other_lecturer, slides):
    ask(lecturer, slides, 1, [(student, 0)])
    end(lecturer, slides)
    version = items(student)[slides, 1]["version"]
    assert [person.get(LIST).status_code for person in (lecturer, outsider, other_lecturer)] == [403] * 3
    assert student.get("/api/courses/CRS-NONE/another-look").status_code == 404
    assert [decide(person, slides, 1, version=version).status_code for person in (lecturer, outsider)] == [403] * 2
    assert decide(student, 999, 1, version=version).status_code == 404 and decide(student, slides, 99, version=version).status_code == 404
    assert error_code(decide(student2, slides, 1, version=version)) == (409, "LIST_CHANGED")
    # Nothing that the lecturer can open says who has a list, or how long it is.
    decide(student, slides, 1)
    for path in (f"/api/courses/{COURSE}/next-class", f"/api/sessions/{slides}/question-heatmap", f"/api/sessions/{slides}/polls", f"/api/sessions/{slides}/plan"):
        text = lecturer.get(path).text
        assert STUDENT not in text and "another" not in text and "cleared" not in text


# ---- Clear now, not yet, undo ----
def test_clear_undo_and_a_new_reason(lecturer, student, slides):
    ask(lecturer, slides, 1, [(student, 0)])
    end(lecturer, slides)
    cleared = decide(student, slides, 1).json()
    assert cleared["cleared"] and items(student) == {} and student.get(LIST).json()["had_items"]
    assert not decide(student, slides, 1, "undo", cleared["version"]).json()["cleared"]
    assert items(student)[slides, 1]["reasons"] == ["vote"]
    decide(student, slides, 1)
    # A new bookmark brings the slide back, with the new reason only. Changing the text of the note does not.
    note = mark(student, slides, 1)
    assert items(student)[slides, 1]["reasons"] == ["bookmark"]
    decide(student, slides, 1)
    student.put(f"/api/sessions/{slides}/notes/1", json={"text": "more", "bookmark": True, "version": note["version"]})
    assert items(student) == {}


def test_undo_returns_only_what_the_last_clear_took(lecturer, student, slides):
    ask(lecturer, slides, 1, [(student, 0)])
    end(lecturer, slides)
    decide(student, slides, 1)
    mark(student, slides, 1)
    version = decide(student, slides, 1).json()["version"]
    decide(student, slides, 1, "undo", version)
    assert items(student)[slides, 1]["reasons"] == ["bookmark"]


def test_an_old_tab_changes_nothing(lecturer, student, slides, db):
    ask(lecturer, slides, 1, [(student, 0)])
    end(lecturer, slides)
    old = items(student)[slides, 1]["version"]
    assert decide(student, slides, 1, "keep", old).status_code == 200 and (slides, 1) in items(student)
    assert error_code(decide(student, slides, 1, "clear", old)) == (409, "LIST_CHANGED")
    seen = items(student)[slides, 1]["version"]
    mark(student, slides, 1)  # a reason that the other tab has not seen
    assert error_code(decide(student, slides, 1, "clear", seen)) == (409, "LIST_CHANGED")
    now = items(student)[slides, 1]["version"]
    with ThreadPoolExecutor(4) as pool:
        codes = list(pool.map(lambda _: decide(student, slides, 1, "clear", now).status_code, range(4)))
    assert sorted(codes) == [200, 409, 409, 409] and db.query(models.SlideLook).count() == 1


def test_nothing_is_decided_during_the_lecture(lecturer, student, slides):
    mark(student, slides, 1)
    assert error_code(decide(student, slides, 1, version="x")) == (409, "NOT_ENDED")


# ---- The question again ----
def test_the_answer_comes_only_after_solving_or_asking(lecturer, student, slides, db):
    poll = ask(lecturer, slides, 1, [(student, 0)])
    assert error_code(student.post(f"/api/retry/{poll}/answer", json={"option": 1})) == (409, "NOT_ENDED")
    end(lecturer, slides)
    listed = lambda: student.get(LIST).json()["lectures"][0]["questions"][0]
    assert listed()["correct_option"] is None and listed()["tries"] == 0
    wrong = student.post(f"/api/retry/{poll}/answer", json={"option": 0}).json()
    assert wrong["correct"] is False and wrong["correct_option"] is None and listed()["correct_option"] is None
    assert student.post(f"/api/retry/{poll}/answer", json={"option": 9}).status_code == 400
    assert student.post(f"/api/retry/{poll}/reveal").json()["correct_option"] == 1 and not listed()["solved"]
    right = student.post(f"/api/retry/{poll}/answer", json={"option": 1}).json()
    assert right["correct"] and right["solved"] and right["tries"] == 2 and listed()["correct_option"] == 1
    assert (slides, 1) in items(student)  # solving is not the same as "Clear now"
    assert db.query(models.QuestionRetry).count() == 1 and db.query(models.PracticeAttempt).count() == 0


def test_a_retry_changes_no_number_of_the_class(lecturer, student, student2, sign_in, slides):
    group = [student, student2, sign_in("student3@example.com")]
    poll = ask(lecturer, slides, 1, [(person, 0) for person in group])
    end(lecturer, slides)
    pages = [f"/api/sessions/{slides}/polls", f"/api/courses/{COURSE}/next-class", f"/api/courses/{COURSE}/practice"]
    before = [lecturer.get(path).json() for path in pages]
    for person in group:
        assert person.post(f"/api/retry/{poll}/answer", json={"option": 1}).json()["correct"]
    assert [lecturer.get(path).json() for path in pages] == before


def test_a_practice_question_uses_the_practice_that_exists(lecturer, student, slides):
    poll = ask(lecturer, slides, 1, [(student, 0)])
    end(lecturer, slides)
    student.post(f"/api/retry/{poll}/answer", json={"option": 0})
    lecturer.patch(f"/api/polls/{poll}/practice", json={"in_practice": True})
    question = student.get(LIST).json()["lectures"][0]["questions"][0]
    assert question["practice"] and question["tries"] == 0
    for action in ("answer", "reveal"):
        assert error_code(student.post(f"/api/retry/{poll}/{action}", json={"option": 1})) == (409, "IN_PRACTICE")
    # Another right answer: an earlier try is judged again.
    lecturer.patch(f"/api/polls/{poll}/practice", json={"in_practice": False, "correct_option": 0})
    assert student.get(LIST).json()["lectures"][0]["questions"][0]["solved"] and items(student) == {}


def test_a_try_never_tells_the_server_that_somebody_was_lost(lecturer, student, student2, slides, db):
    """Without a reason that the server knows, the slide is listed only because of a mark on the phone."""
    poll = ask(lecturer, slides, 1, [(student, 1)])
    end(lecturer, slides)
    for person in (student, student2):  # voted right, and never voted
        assert person.post(f"/api/retry/{poll}/answer", json={"option": 0}).json()["correct_option"] is None
        assert person.post(f"/api/retry/{poll}/reveal").json()["correct_option"] == 1
        assert person.post(f"/api/retry/{poll}/answer", json={"option": 1}).json()["solved"]
    assert db.query(models.QuestionRetry).count() == 0


def test_who_may_try_and_what(lecturer, student, outsider, slides):
    poll = ask(lecturer, slides, 1, [(student, 0)])
    plain = lecturer.post(f"/api/sessions/{slides}/polls", json={"question": "Break?", "options": ["a", "b"]}).json()["poll_id"]
    end(lecturer, slides)
    for action in ("answer", "reveal"):
        assert [person.post(f"/api/retry/{poll}/{action}", json={"option": 1}).status_code for person in (lecturer, outsider)] == [403] * 2
        assert student.post(f"/api/retry/999/{action}", json={"option": 1}).status_code == 404
        assert error_code(student.post(f"/api/retry/{plain}/{action}", json={"option": 1})) == (409, "NO_ANSWER")


def test_deleting_the_lecture_deletes_everything(lecturer, student, slides, db):
    poll = ask(lecturer, slides, 1, [(student, 0)])
    end(lecturer, slides)
    student.post(f"/api/retry/{poll}/answer", json={"option": 0})
    decide(student, slides, 1)
    assert lecturer.delete(f"/api/sessions/{slides}").status_code == 200
    assert db.query(models.SlideLook).count() == db.query(models.QuestionRetry).count() == 0
    assert student.get(LIST).json() == {"had_items": False, "live": [], "lectures": []}


def test_the_example_course_has_a_true_list_that_comes_back_for_the_next_visitor(student, student2, app):
    example.prepare(SessionLocal, COURSE)
    first = min(key[0] for key in items(student))
    assert {key: item["reasons"] for key, item in items(student).items()} == {(first, 2): ["vote"], (first, 3): ["bookmark"]}
    assert items(student2) == {}
    decide(student, first, 2)
    example.prepare(SessionLocal, COURSE)
    assert len(items(student)) == 2
