"""Ask to go over it in class: from the student's private list to the lecturer's plan, as a number and nothing more."""

import pytest
from conftest import COURSE, STUDENT
from sqlalchemy import event

from backend.accounts import sandbox
from backend.core import database, models
from backend.courses import evidence
from test_another_look import decide, end, items, mark, slides  # noqa: F401 (slides is a fixture)
from test_planning import by_kind, concept, ended, question

NEXT, PLAN, PREP = (f"/api/courses/{COURSE}/{name}" for name in ("next-class", "plan", "prep"))
STEPS, LIST = f"/api/courses/{COURSE}/my-steps", f"/api/courses/{COURSE}/another-look"


@pytest.fixture
def group(student, student2, sign_in):
    return [student, student2, sign_in("student3@example.com")]


def ask(person, lecture, slide=1, on=True, status=200):
    answer = person.request("PUT" if on else "DELETE", f"/api/sessions/{lecture}/another-look/{slide}/ask")
    assert answer.status_code == status, answer.text
    return answer


def deck(db, count=3, **more):
    lecture = ended(db, **more)
    db.get(models.Session, lecture).slide_count = count
    db.commit()
    return lecture


def crowd(db, lecture, slide, count, **more):
    db.add_all(models.SlideRequest(session_id=lecture, slide=slide, student_email=f"s{n}@example.com", **more) for n in range(count))
    db.commit()


def suggested(lecturer):
    return [(row["kind"], row["slide"], row["evidence"].get("asked")) for row in lecturer.get(NEXT).json()["suggestions"]]


def add(lecturer, row):
    return lecturer.post(PLAN, json={key: row[key] for key in ("kind", "source_id", "label")})


def lists(person, lecture):
    row = next(row for row in person.get(LIST).json()["lectures"] if row["session_id"] == lecture)
    return row["requests"], row["planned"], row["covered"]


# ---- The number ----
def test_nothing_below_three_and_each_student_counts_once(lecturer, group, db):
    lecture = deck(db)
    before = lecturer.get(NEXT).text
    for person in group[:2]:
        ask(person, lecture), ask(person, lecture)
    assert lecturer.get(NEXT).text == before  # not even a hint
    assert add(lecturer, {"kind": "asked", "source_id": f"{lecture}:1", "label": "x"}).status_code == 404
    ask(group[2], lecture)
    row = by_kind(lecturer)["asked"]
    assert row["evidence"] == {"type": "asked", "asked": 3} and (row["slide"], row["session_id"]) == (1, lecture)
    ask(group[0], lecture, on=False), ask(group[0], lecture, on=False)
    assert lecturer.get(NEXT).text == before
    assert [lists(person, lecture)[0] for person in group] == [[], [1], [1]]


def test_a_removed_student_changes_no_number(lecturer, group, db):
    lecture = deck(db)
    for person in group:
        ask(person, lecture)
    before = lecturer.get(NEXT).json()["suggestions"]
    assert lecturer.delete(f"/api/courses/{COURSE}/students/{STUDENT}").status_code == 200
    assert lecturer.get(NEXT).json()["suggestions"] == before


def test_clear_now_takes_the_request_back_and_undo_does_not_send_it(lecturer, group, slides, db):
    mark(group[0], slides, 2)
    end(lecturer, slides)
    for person in group:
        ask(person, slides, 2)
    assert suggested(lecturer) == [("asked", 2, 3)]
    decide(group[0], slides, 2, "keep")
    assert suggested(lecturer) == [("asked", 2, 3)]
    shown = items(group[0])[slides, 2]["version"]
    version = decide(group[0], slides, 2).json()["version"]
    assert version != shown and suggested(lecturer) == [] and lists(group[0], slides)[0] == []
    decide(group[0], slides, 2, "undo", version)
    assert (slides, 2) in items(group[0]) and suggested(lecturer) == [] and lists(group[0], slides)[0] == []


def test_a_request_of_a_slide_that_only_the_phone_knows_stays_visible_to_its_student(student, student2, db):
    lecture = deck(db)
    ask(student, lecture, 3)
    data = student.get(LIST).json()
    assert data["had_items"] and data["lectures"][0]["items"] == [] and lists(student, lecture) == ([3], [], [])
    assert lists(student2, lecture) == ([], [], []) and not student2.get(LIST).json()["had_items"]
    row = db.query(models.SlideRequest).one()
    assert {column.name for column in row.__table__.columns} == {"id", "session_id", "student_email", "slide", "created_at"}


# ---- Who and when ----
def test_who_may_ask_and_when(lecturer, student, outsider, slides):
    for on in (True, False):
        ask(student, slides, 1, on, status=409)
    end(lecturer, slides)
    for on in (True, False):
        for person in (lecturer, outsider):
            ask(person, slides, 1, on, status=403)
        ask(student, slides, 99, on, status=404), ask(student, 999, 1, on, status=404)
    assert sandbox.ALLOWED.fullmatch(f"/api/sessions/{slides}/another-look/1/ask")


def test_no_payload_or_notification_tells_who_asked(lecturer, group, db):
    lecture = deck(db)
    for person in group:
        ask(person, lecture)
    add(lecturer, by_kind(lecturer)["asked"])
    for url in (NEXT, f"/api/sessions/{lecture}/plan", f"/api/sessions/{lecture}/heatmap", "/api/notifications"):
        assert not any(text in lecturer.get(url).text for text in (STUDENT, "student2", "student3", "student_email")), url
    for person in group:  # a student sees no number
        assert "asked\":" not in person.get(LIST).text + person.get(STEPS).text


# ---- One row for one slide ----
def test_requests_join_the_row_of_the_same_slide(lecturer, db):
    lecture = deck(db, 5)
    db.add(models.SlidePulse(session_id=lecture, slide=1, peak=5))
    db.commit()
    concept(db, lecture, [[1, 1, 1]], slide=2), concept(db, lecture, [[0, 0, 0]], slide=3), question(db, lecture, slide=4, me_too=9)
    for slide, count in ((1, 3), (2, 4), (3, 5), (4, 6)):
        crowd(db, lecture, slide, count)
    rows = lecturer.get(NEXT).json()["suggestions"]
    # Most answers on slide 3 were correct, so there was no row to join. The question of one student is its own topic.
    assert [(row["kind"], row["slide"], row["evidence"].get("asked")) for row in rows] == [
        ("asked", 4, 6), ("question", 4, None), ("asked", 3, 5), ("poll", 2, 4), ("lost", 1, 3)]
    assert rows[4]["evidence"]["peak"] == 5 and rows[3]["evidence"]["voters"] == 3
    assert not any(evidence.INTERNAL[0] in row or "again" in row for row in rows)
    for row in rows:
        add(lecturer, row)
    data = lecturer.get(NEXT).json()
    assert data["suggestions"] == []
    assert {(row["kind"], row["slide"]): row["evidence"].get("asked") for row in data["plan"]} == {
        ("asked", 4): 6, ("question", 4): None, ("asked", 3): 5, ("poll", 2): 4, ("lost", 1): 3}


def test_a_request_about_an_old_lecture_or_one_without_slides_is_suggested(lecturer, db):
    old = deck(db)
    crowd(db, old, 1, 3)
    for _ in range(5):
        new = ended(db, title="Sockets")
    assert suggested(lecturer) == [("asked", 1, 3)]  # nobody who asked is forgotten because newer lectures came
    assert add(lecturer, by_kind(lecturer)["asked"]).status_code == 200
    crowd(db, new, 0, 3)
    row = by_kind(lecturer)["asked"]
    assert (row["label"], row["slide"], row["source_id"]) == ("Sockets", None, f"{new}:0")
    assert add(lecturer, row).status_code == 200 and suggested(lecturer) == []


def test_requests_add_no_query_for_each_slide(lecturer, db):
    def count():
        seen = []
        listen = lambda *args: seen.append(args[2])  # noqa: E731
        event.listen(database.engine, "before_cursor_execute", listen)
        try:
            lecturer.get(NEXT)
        finally:
            event.remove(database.engine, "before_cursor_execute", listen)
        return len(seen)
    crowd(db, deck(db), 1, 3)
    one = count()
    for _ in range(4):
        lecture = deck(db)
        crowd(db, lecture, 1, 3), crowd(db, lecture, 2, 3)
    assert count() == one


# ---- What the student learns about the plan ----
def test_planned_is_told_only_when_the_topic_is_in_the_preparation(lecturer, group, db):
    lecture = deck(db)
    for person in group:
        ask(person, lecture)
    row = by_kind(lecturer)["asked"]
    item = add(lecturer, row).json()["id"]
    assert lists(group[0], lecture) == ([1], [], [])  # the plan itself is private
    lecturer.put(PREP, json={"topics": ["Something else"]})
    assert lists(group[0], lecture) == ([1], [], [])
    lecturer.put(PREP, json={"topics": [row["label"]]})
    assert [lists(person, lecture) for person in group] == [([1], [1], [])] * 3
    lecturer.delete(f"/api/plan/{item}")
    assert lists(group[0], lecture) == ([1], [], [])


def test_a_covered_topic_answers_the_requests(lecturer, group, db):
    lecture = deck(db)
    for person in group:
        ask(person, lecture)
    row = by_kind(lecturer)["asked"]
    item = add(lecturer, row).json()["id"]
    lecturer.put(PREP, json={"topics": [row["label"]]})
    lecturer.post("/api/sessions/start", json={"course_id": COURSE})  # takes the preparation
    lecturer.patch(f"/api/plan/{item}", json={"done": True})
    data = lecturer.get(NEXT).json()
    assert data["suggestions"] == [] and data["plan"][0]["evidence"] is None
    assert lists(group[0], lecture) == ([], [], [1])
    assert [topic["topic"] for topic in group[0].get(STEPS).json()["explained"]] == [row["label"]]
    lecturer.patch(f"/api/plan/{item}", json={"done": False})  # ticked by mistake
    assert lecturer.get(NEXT).json()["plan"][0]["evidence"]["asked"] == 3 and lists(group[0], lecture)[0] == [1]


def test_a_covered_topic_comes_back_only_after_three_new_requests(lecturer, group, db):
    lecture = deck(db)
    crowd(db, lecture, 1, 4)
    row = by_kind(lecturer)["asked"]
    item = add(lecturer, row).json()["id"]
    lecturer.patch(f"/api/plan/{item}", json={"done": True})
    for person in group[:2]:
        ask(person, lecture)
    assert suggested(lecturer) == [] and lists(group[0], lecture) == ([1], [], [])  # a new request, and the topic was never shared
    ask(group[2], lecture)
    assert suggested(lecturer) == [("asked", 1, 3)]
    assert add(lecturer, row).json() == {"id": item, "already": False}
    assert suggested(lecturer) == [] and not lecturer.get(NEXT).json()["plan"][0]["done"]


def test_asking_again_after_the_class_went_back_is_a_new_request(lecturer, group, db):
    lecture = deck(db)
    for person in group:
        ask(person, lecture)
    item = add(lecturer, by_kind(lecturer)["asked"]).json()["id"]
    lecturer.patch(f"/api/plan/{item}", json={"done": True})
    assert suggested(lecturer) == []
    for person in group:
        ask(person, lecture)
    assert suggested(lecturer) == [("asked", 1, 3)]


def test_deleting_the_lecture_or_the_course_deletes_the_requests(lecturer, student, slides, db):
    end(lecturer, slides)
    ask(student, slides)
    assert lecturer.delete(f"/api/sessions/{slides}").status_code == 200
    assert db.query(models.SlideRequest).count() == 0
    crowd(db, deck(db), 1, 3)
    db.delete(db.query(models.Course).filter_by(course_id=COURSE).one())
    db.commit()
    assert db.query(models.SlideRequest).count() == 0


def test_whoever_asked_learns_that_the_class_went_back_also_when_the_topic_was_not_shared(lecturer, group, db):
    lecture = deck(db)
    for person in group:
        ask(person, lecture)
    item = add(lecturer, by_kind(lecturer)["asked"]).json()["id"]
    lecturer.patch(f"/api/plan/{item}", json={"done": True})
    assert lists(group[0], lecture) == ([], [], [1])
    # Removing the covered topic does not bring back requests that were already answered.
    lecturer.delete(f"/api/plan/{item}")
    assert suggested(lecturer) == [] and db.query(models.SlideRequest).count() == 0
