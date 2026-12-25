"""The class plan that runs the lecture: written before class, one part at a time, and nothing gets lost."""
from datetime import timedelta

import pytest

from backend.core import models
from conftest import COURSE, STUDENT
from test_attendance import error_code

QUESTION = {"kind": "question", "title": "What does range(5) end with?", "minutes": 5, "options": ["4", "5"], "correct_option": 0}
TASK = {"kind": "task", "title": "Trace the loop in pairs", "minutes": 6}
TALK = {"kind": "talk", "title": "Loops", "minutes": 15}


def add(lecturer, body, **extra):
    answer = lecturer.post(f"/api/courses/{COURSE}/parts", json={**body, **extra})
    assert answer.status_code == 200, answer.text
    return answer.json()["id"]


def do(client, part, action, **body):
    return client.post(f"/api/parts/{part}/{action}", json=body)


def start_lecture(lecturer):
    return lecturer.post("/api/sessions/start", json={"course_id": COURSE}).json()["session_id"]


def parts(client, lecture):
    return client.get(f"/api/sessions/{lecture}/parts").json()["parts"]


def screen(client, lecture, view=""):
    with client.websocket_connect(f"/ws/sessions/{lecture}{view}") as socket:
        socket.receive_json()
        return socket.receive_json()


@pytest.fixture
def planned(lecturer):
    ids = [add(lecturer, body) for body in (TALK, QUESTION, TASK)]
    return start_lecture(lecturer), ids


def test_the_plan_of_the_evening_becomes_the_lecture(lecturer, planned):
    lecture, ids = planned
    assert [part["id"] for part in parts(lecturer, lecture)] == ids
    assert lecturer.get(f"/api/courses/{COURSE}/next-class").json()["parts"] == []  # it is in the lecture now


def test_students_and_the_projector_never_see_what_comes_next(lecturer, student, planned):
    lecture, (talk, question, _) = planned
    do(lecturer, talk, "start")
    for view in (screen(student, lecture), screen(lecturer, lecture, "?view=projector")):
        assert view["part"]["title"] == "Loops" and "range(5)" not in str(view) and "parts_rev" not in view
    assert [part["title"] for part in parts(student, lecture)] == ["Loops"]
    do(lecturer, question, "start")
    seen = screen(student, lecture)
    assert seen["polls"][0]["question"] == QUESTION["title"] and seen["polls"][0]["correct_option"] is None
    assert "correct_option" not in seen["part"] and "correct_option" not in str(parts(student, lecture))


def test_starting_the_next_part_ends_the_one_before(lecturer, planned):
    lecture, (talk, question, task) = planned
    do(lecturer, question, "start")
    assert do(lecturer, question, "start").status_code == 200  # a second click
    assert len(lecturer.get(f"/api/sessions/{lecture}/polls").json()) == 1
    do(lecturer, task, "start")
    assert lecturer.get(f"/api/sessions/{lecture}/polls").json()[0]["is_active"] is False
    assert {part["id"]: part["status"] for part in parts(lecturer, lecture)} == {talk: "planned", question: "done", task: "current"}
    assert error_code(do(lecturer, question, "start")) == (409, "PART_STARTED")  # an old window


def test_one_clock_for_every_screen(lecturer, student, planned, db):
    lecture, (_, _, task) = planned
    do(lecturer, task, "start")
    for client, view in ((student, ""), (lecturer, ""), (lecturer, "?view=projector")):
        assert 355 <= screen(client, lecture, view)["part"]["seconds_left"] <= 360
    db.get(models.ClassPart, task).clock_ends = models.utcnow() - timedelta(minutes=3)
    db.commit()
    assert screen(student, lecture)["part"]["seconds_left"] == 0  # time is up, and the task goes on until the lecturer ends it
    assert 115 <= do(lecturer, task, "extend").json()["seconds_left"] <= 120
    do(lecturer, task, "end")
    assert screen(student, lecture)["part"] is None
    assert error_code(do(lecturer, task, "extend")) == (409, "NO_CLOCK")


def test_signals_are_totals_from_three_students(lecturer, student, student2, sign_in, planned):
    lecture, (_, _, task) = planned
    assert error_code(do(student, task, "signal", state="done")) == (409, "TASK_ENDED")  # not started yet
    do(lecturer, task, "start")
    do(student, task, "signal", state="stuck")
    do(student, task, "signal", state="more")  # one answer for each student
    do(student2, task, "signal", state="done")
    assert screen(lecturer, lecture)["signals"] == {"few": True, "any": True}
    do(sign_in("student3@example.com"), task, "signal", state="done")
    assert screen(lecturer, lecture)["signals"] == {"done": 2, "more": 1, "stuck": 0}
    assert "signals" not in screen(student, lecture) and "signals" not in screen(lecturer, lecture, "?view=projector")
    assert STUDENT not in str(parts(lecturer, lecture))
    assert student.get(f"/api/sessions/{lecture}/parts").json()["my_signal"] == "more"
    do(lecturer, task, "extend")  # who needed time got it, and can say so again
    assert student.get(f"/api/sessions/{lecture}/parts").json()["my_signal"] is None
    do(student2, task, "signal", state=None)
    assert screen(lecturer, lecture)["signals"]["few"]


def test_what_was_not_reached_moves_or_is_dropped(lecturer, student, planned):
    lecture, (talk, question, task) = planned
    do(lecturer, talk, "start")
    assert do(lecturer, question, "leave", to="drop").json() == {"status": "dropped"}
    lecturer.post(f"/api/sessions/{lecture}/close", json={})  # the task was simply not reached
    assert [(part["title"], part["status"]) for part in parts(student, lecture)] == [
        ("Loops", "done"), (QUESTION["title"], "dropped")]  # the next class is a surprise
    assert [part["status"] for part in parts(lecturer, lecture)] == ["done", "dropped", "moved"]
    [draft] = lecturer.get(f"/api/courses/{COURSE}/next-class").json()["parts"]
    assert (draft["title"], draft["moved_from"], draft["minutes"]) == (TASK["title"], task, 6)
    following = start_lecture(lecturer)
    assert [part["title"] for part in parts(lecturer, following)] == [TASK["title"]]


def test_a_task_in_the_middle_of_a_class_without_a_plan(lecturer, lecture):
    part = add(lecturer, TASK, session_id=lecture)
    do(lecturer, part, "start")
    assert screen(lecturer, lecture)["part"]["title"] == TASK["title"]


def test_editing_ordering_and_the_limit(lecturer):
    first, second = add(lecturer, TALK), add(lecturer, TASK)
    order = f"/api/courses/{COURSE}/parts/order"
    assert lecturer.post(order, json={"ids": [second, first]}).status_code == 200
    assert error_code(lecturer.post(order, json={"ids": [second]})) == (409, "PLAN_CHANGED")
    assert lecturer.patch(f"/api/parts/{first}", json=QUESTION).json()["options"] == ["4", "5"]
    assert [p["id"] for p in lecturer.get(f"/api/courses/{COURSE}/next-class").json()["parts"]] == [second, first]
    assert lecturer.delete(f"/api/parts/{second}").status_code == 200
    for _ in range(7):
        add(lecturer, TALK)
    assert lecturer.post(f"/api/courses/{COURSE}/parts", json=TALK).status_code == 409
    for wrong in ({**QUESTION, "options": ["4", "4"]}, {**QUESTION, "options": None}, {**QUESTION, "correct_option": 2},
                  {**TASK, "minutes": 0}):
        assert lecturer.post(f"/api/courses/{COURSE}/parts", json=wrong).status_code == 422


def test_deleting_a_lecture_or_a_course_deletes_its_parts(lecturer, planned, db):
    lecture, _ = planned
    lecturer.post(f"/api/sessions/{lecture}/close", json={})
    assert lecturer.delete(f"/api/sessions/{lecture}").status_code == 200
    assert {part.session_id for part in db.query(models.ClassPart)} == {None}  # the copies for the next class
    assert lecturer.delete(f"/api/courses/{COURSE}").status_code == 200
    db.expire_all()
    assert db.query(models.ClassPart).count() == 0


def test_a_student_cannot_run_the_lecture(student, planned):
    _, (talk, *_) = planned
    assert {do(student, talk, action, **body).status_code for action, body in
            (("start", {}), ("end", {}), ("extend", {}), ("leave", {"to": "drop"}))} == {403}


def test_a_task_that_was_not_planned_is_added_and_started_in_one_request(lecturer, lecture):
    body = {"kind": "task", "title": "Now", "minutes": 2, "session_id": lecture, "start": True}
    assert lecturer.post(f"/api/courses/{COURSE}/parts", json=body).json()["status"] == "current"


def test_a_long_plan_can_still_be_reordered(lecturer, db):
    db.query(models.ClassPart).filter_by(course_id=COURSE, session_id=None).delete()
    db.add_all(models.ClassPart(course_id=COURSE, position=i, kind="talk", title=f"T{i}", minutes=1) for i in range(1, 12))
    db.commit()
    ids = [part["id"] for part in lecturer.get(f"/api/courses/{COURSE}/next-class").json()["parts"]]
    assert lecturer.post(f"/api/courses/{COURSE}/parts/order", json={"ids": ids[::-1]}).status_code == 200


def topic(lecturer, label):
    return lecturer.post(f"/api/courses/{COURSE}/plan", json={"kind": "own", "label": label}).json()["id"]


def linked(db, part):
    db.expire_all()
    return db.get(models.Poll, db.get(models.ClassPart, part).poll_id).plan_item_id


def test_a_question_part_checks_the_open_topic_with_the_same_text(lecturer, student, db):
    item = topic(lecturer, QUESTION["title"])
    part = add(lecturer, {**QUESTION, "title": f"  {QUESTION['title']} "})
    lecture = start_lecture(lecturer)
    do(lecturer, part, "start")
    assert linked(db, part) == item
    do(lecturer, part, "end")
    plan = lecturer.get(f"/api/sessions/{lecture}/plan").json()["plan"]
    assert [row["now"] is not None for row in plan if row["id"] == item] == [True]  # the topic has its answer
    assert "plan_item_id" not in screen(student, lecture)["polls"][0]


def test_a_question_part_is_never_linked_by_a_guess(lecturer, db):
    lecture = start_lecture(lecturer)

    def ask(title):
        part = add(lecturer, {**QUESTION, "title": title}, session_id=lecture, start=True)
        return linked(db, part)
    topic(lecturer, "Stacks"), topic(lecturer, "Stacks")
    assert ask("Stacks") is None  # two topics
    done = topic(lecturer, "Queues")
    lecturer.patch(f"/api/plan/{done}", json={"done": True})
    assert ask("Queues") is None  # covered already
    topic(lecturer, "Trees")
    assert ask("trees") is None and ask("Trees and heaps") is None  # not the same text
    lecturer.post("/api/courses", json={"title": "Another course"})
    other = next(c["course_id"] for c in lecturer.get("/api/courses").json() if c["title"] == "Another course")
    lecturer.post(f"/api/courses/{other}/plan", json={"kind": "own", "label": "Graphs"})
    assert ask("Graphs") is None  # the plan of another course


def test_a_part_remembers_its_topic_when_its_words_change(lecturer, db):
    """Made from a topic, edited, not reached, moved to the next class and asked there: the result still finds the topic."""
    item = topic(lecturer, "Why does pop fail?")
    part = add(lecturer, {**QUESTION, "title": "What does pop return?"}, plan_item_id=item)
    assert lecturer.patch(f"/api/parts/{part}", json={**QUESTION, "title": "What does an empty pop return?"}).json()["plan_item_id"] == item
    first = start_lecture(lecturer)
    lecturer.post(f"/api/sessions/{first}/close", json={"approve_mismatch": True})
    start_lecture(lecturer)
    moved = db.query(models.ClassPart).filter_by(moved_from=part).one().id
    do(lecturer, moved, "start")
    assert linked(db, moved) == item


def test_a_part_can_only_come_from_a_topic_of_its_course(lecturer, db):
    lecturer.post("/api/courses", json={"title": "Another course"})
    other = next(c["course_id"] for c in lecturer.get("/api/courses").json() if c["title"] == "Another course")
    foreign = lecturer.post(f"/api/courses/{other}/plan", json={"kind": "own", "label": "Graphs"}).json()["id"]
    for wrong in (foreign, 999):
        answer = lecturer.post(f"/api/courses/{COURSE}/parts", json={"kind": "talk", "title": "x", "minutes": 5, "plan_item_id": wrong})
        assert answer.status_code == 404
    assert db.query(models.ClassPart).count() == 0
    mine = topic(lecturer, "Trees")
    part = add(lecturer, {"kind": "talk", "title": "Trees", "minutes": 5}, plan_item_id=mine)
    lecturer.delete(f"/api/plan/{mine}")  # the part stays, without the topic
    db.expire_all()
    assert db.get(models.ClassPart, part).topic is None
