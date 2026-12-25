"""Preparation, the next-class plan and the student's next steps."""
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import pytest
from conftest import COURSE, LECTURER, STUDENT, STUDENT2
from sqlalchemy import event

from backend.classroom import attendance, media
from backend.core import database, models
from backend.courses import evidence

STUDENT3 = "student3@example.com"
PREP, PLAN, NEXT, STEPS = (f"/api/courses/{COURSE}/{name}" for name in ("prep", "plan", "next-class", "my-steps"))
NAMES = ("Noa", "Omer", "Lior", "@example.com")


@pytest.fixture
def student3(sign_in):
    return sign_in(STUDENT3)


def ended(db, title=None, course=COURSE):
    lecture = models.Session(course_id=course, title=title, is_active=False)
    db.add(lecture)
    db.commit()
    return lecture.id


def concept(db, session_id, rounds, question="Which one?", **fields):
    """rounds = one list of chosen options per vote. Option 0 is correct. Student n votes n-th."""
    poll = models.Poll(session_id=session_id, question=question, options=["a", "b"], is_active=False,
                       is_concept=True, correct_option=0, round=len(rounds), **fields)
    poll.votes = [models.PollVote(round=number, student_email=f"s{i}@example.com", option=option)
                  for number, votes in enumerate(rounds, 1) for i, option in enumerate(votes) if option is not None]
    db.add(poll)
    db.commit()
    return poll.id


def question(db, session_id, email=STUDENT, me_too=0, replies=(), message="Why?", **fields):
    post = models.ForumPost(session_id=session_id, student_email=email, student_name="Noa Student", message=message,
                            **fields)
    post.supports = [models.QuestionSupport(student_email=f"m{i}@example.com") for i in range(me_too)]
    post.replies = [models.ForumReply(author_email=e, author_name="x", message="Because") for e in replies]
    db.add(post)
    db.commit()
    return post.id


def by_kind(client):
    return {item["kind"]: item for item in client.get(NEXT).json()["suggestions"]}


def count_queries(client, url):
    statements = []

    def record(_c, _cur, statement, *_):
        statements.append(statement)
    event.listen(database.engine, "before_cursor_execute", record)
    try:
        assert client.get(url).status_code == 200
    finally:
        event.remove(database.engine, "before_cursor_execute", record)
    return statements


# ---- Preparation ----
def test_prep_reaches_students_once_and_only_an_open_one_can_be_answered(lecturer, student):
    saved = lecturer.put(PREP, json={"goal": "Know loops", "resource_url": "https://example.org/a?b=1",
                                     "topics": ["for", "while"]}).json()
    lecturer.put(PREP, json={"goal": "Know loops well", "topics": ["for", "while"]})
    notices = [n for n in student.get("/api/notifications").json()["items"] if n["kind"] == "new_prep"]
    assert len(notices) == 1
    prep = student.get(STEPS).json()["prep"]
    assert prep == {"id": saved["id"], "goal": "Know loops well", "resource_url": None, "topics": ["for", "while"],
                    "my_needs": None}
    assert student.post(PREP + "/answer", json={"prep_id": prep["id"], "needs": [1, 1]}).json() == {"my_needs": [1]}
    assert student.post(PREP + "/answer", json={"prep_id": prep["id"], "needs": [0]}).status_code == 200
    after = student.get(STEPS).json()
    assert after["prep"]["my_needs"] == [0] and "prep" not in [s["kind"] for s in after["steps"]]
    assert lecturer.delete(PREP).status_code == 200
    assert lecturer.delete(PREP).status_code == 404
    closed = student.post(PREP + "/answer", json={"prep_id": prep["id"], "needs": []})
    assert (closed.status_code, closed.json()["detail"]["code"]) == (409, "PREP_CLOSED")


@pytest.mark.parametrize("body", [
    {}, {"goal": "  "}, {"goal": "x" * 301}, {"topics": ["a", "a"]}, {"topics": list("abcde")}, {"topics": [" "]},
    {"topics": ["x" * 121]}])
def test_prep_needs_a_goal_or_a_topic(lecturer, body):
    assert lecturer.put(PREP, json=body).status_code in (400, 422)


@pytest.mark.parametrize("url", [
    "http://example.org", "javascript:alert(1)", "data:text/html,x", "//example.org", "example.org", "https://",
    "https://user:pw@example.org", "https://user@example.org", "https://good.org\\@evil.org", "https://exa mple.org",
    "https://example.org/\nx", "https://example.org:x/", "https://[bad", 'https://example.org/"><b>',
    "https://example.org/" + "a" * 500])
def test_bad_links_are_refused(lecturer, url):
    assert lecturer.put(PREP, json={"goal": "x", "resource_url": url}).status_code in (400, 422)
    assert lecturer.get(NEXT).json()["prep"] is None


def test_topics_are_fixed_after_the_first_answer(lecturer, student):
    first = lecturer.put(PREP, json={"topics": ["old"]}).json()
    second = lecturer.put(PREP, json={"topics": ["new", "old"]}).json()
    # The student's page still shows the old list, where index 0 meant another topic.
    stale = student.post(PREP + "/answer", json={"prep_id": first["id"], "needs": [0]})
    assert (stale.status_code, stale.json()["detail"]["code"]) == (409, "PREP_CLOSED")
    assert len([n for n in student.get("/api/notifications").json()["items"] if n["kind"] == "new_prep"]) == 1
    student.post(PREP + "/answer", json={"prep_id": second["id"], "needs": [0]})
    refused = lecturer.put(PREP, json={"topics": ["old", "new"]})
    assert (refused.status_code, refused.json()["detail"]["code"]) == (409, "PREP_ANSWERED")
    kept = lecturer.put(PREP, json={"goal": "New goal", "resource_url": "https://a.org", "topics": ["new", "old"]})
    assert kept.json()["id"] == second["id"] and kept.json()["topics_locked"]
    assert student.get(STEPS).json()["prep"]["my_needs"] == [0]


def test_totals_hide_small_groups_and_a_removal_reveals_nothing(lecturer, student, student2, student3):
    prep = lecturer.put(PREP, json={"topics": ["a", "b"]}).json()
    assert (prep["answered"], prep["totals_visible"]) == (0, False)
    for client, needs in ((student, [0]), (student2, [0, 1])):
        client.post(PREP + "/answer", json={"prep_id": prep["id"], "needs": needs})
    few = lecturer.get(NEXT).json()
    assert few["prep"]["answered"] is None and few["prep"]["few"] is True
    assert [t["needs"] for t in few["prep"]["topics"]] == [None, None]
    assert few["suggestions"] == []
    student3.post(PREP + "/answer", json={"prep_id": prep["id"], "needs": []})
    full = lecturer.get(NEXT).json()
    assert (full["prep"]["answered"], [t["needs"] for t in full["prep"]["topics"]]) == (3, [2, 1])
    lecturer.delete(f"/api/courses/{COURSE}/students/{STUDENT2}")
    assert lecturer.get(NEXT).json()["prep"] == full["prep"]
    assert not any(name in json.dumps(full) for name in NAMES)


@pytest.mark.parametrize("needs", [[2], [-1], ["0"], [True], [0, 0, 0, 0, 0]])
def test_invalid_answers(lecturer, student, needs):
    prep = lecturer.put(PREP, json={"topics": ["a", "b"]}).json()
    assert student.post(PREP + "/answer", json={"prep_id": prep["id"], "needs": needs}).status_code in (400, 422)


def test_parallel_saves_leave_one_open_prep_and_one_notification(lecturer, student, db):
    with ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(lambda n: lecturer.put(PREP, json={"goal": f"g{n}"}).status_code, range(8)))
    assert codes == [200] * 8
    assert db.query(models.Prep).filter_by(is_open=True).count() == 1
    assert db.query(models.Notification).filter_by(kind="new_prep", recipient_email=STUDENT).count() == 1


def test_parallel_answers_of_one_student_count_once(lecturer, student, db):
    prep = lecturer.put(PREP, json={"topics": ["a"]}).json()
    with ThreadPoolExecutor(6) as pool:
        codes = list(pool.map(lambda _: student.post(
            PREP + "/answer", json={"prep_id": prep["id"], "needs": [0]}).status_code, range(6)))
    assert codes == [200] * 6 and db.query(models.PrepResponse).count() == 1


def test_a_lecture_takes_the_open_prep(lecturer, student, student2, student3, db):
    prep = lecturer.put(PREP, json={"topics": ["a"]}).json()
    for client in (student, student2, student3):
        client.post(PREP + "/answer", json={"prep_id": prep["id"], "needs": [0]})
    session_id = ended(db)
    attendance.attach_prep(db, COURSE, session_id)
    db.commit()
    assert lecturer.get(NEXT).json()["prep"] is None and student.get(STEPS).json()["prep"] is None
    live = lecturer.get(f"/api/sessions/{session_id}/plan").json()
    assert live["prep"]["topics"] == [{"text": "a", "needs": 3}]
    assert by_kind(lecturer)["prep"]["evidence"] == {"type": "prep", "needs": 3, "answered": 3}
    attendance.attach_prep(db, COURSE, session_id)  # nothing open: no error


# ---- Suggestions ----
def test_question_suggestions_are_open_ones_strongest_first(lecturer, db):
    lecture = ended(db, "Loops")
    weak = question(db, lecture, slide=2)
    strong = question(db, lecture, me_too=4, message="How?" + "x" * 300)
    unclear = question(db, lecture, me_too=2, replies=[LECTURER], asker_status="unclear")
    question(db, lecture, me_too=9, replies=[LECTURER], asker_status="got_it")
    question(db, lecture, me_too=9, replies=[LECTURER])
    question(db, lecture, me_too=9, email=LECTURER)
    found = lecturer.get(NEXT).json()["suggestions"]
    assert [s["source_id"] for s in found] == [str(strong), str(unclear), str(weak)]
    assert found[1]["evidence"] == {"type": "question", "me_too": 2, "status": "unclear"}
    assert (found[2]["lecture_title"], found[2]["slide"]) == ("Loops", 2)
    assert len(found[0]["label"]) == 200


def test_poll_evidence_has_its_base_and_compares_only_the_same_people(lecturer, db):
    lecture = ended(db)
    # Round 1: five voters. Round 2: s0 to s2 again and a new voter. Same people: 1 correct, then 2.
    concept(db, lecture, [[0, 1, 1, 0, 0], [0, 0, 1, None, None, 1]])
    assert by_kind(lecturer)["poll"]["evidence"] == {
        "type": "poll", "correct": 2, "voters": 4, "both": {"voters": 3, "before": 1, "after": 2}}


def test_a_revote_without_votes_does_not_hide_the_first_vote(lecturer, db):
    concept(db, ended(db), [[1] * 20, []])
    poll = by_kind(lecturer)["poll"]["evidence"]
    assert (poll["correct"], poll["voters"]) == (0, 20)


@pytest.mark.parametrize("again", [[1], [0, 0]])
def test_one_or_two_second_votes_do_not_hide_the_first_vote(lecturer, db, again):
    concept(db, ended(db), [[1] * 20, again])
    poll = by_kind(lecturer)["poll"]["evidence"]
    assert (poll["correct"], poll["voters"]) == (0, 20)


def test_a_question_that_was_hard_in_class_and_at_home_is_suggested_once(lecturer, db):
    lecture = ended(db)
    poll = concept(db, lecture, [[0, 1, 1]], in_practice=True)
    db.add_all(models.PracticeAttempt(poll_id=poll, student_email=f"s{n}@example.com", first_option=1, last_option=1) for n in range(3))
    db.commit()
    assert "poll" in by_kind(lecturer) and "practice" not in by_kind(lecturer)


@pytest.mark.parametrize("votes, suggested", [([1, 1], False), ([0, 1, 1], True), ([0] * 7 + [1] * 3, False),
                                              ([0] * 6 + [1] * 4, True), ([], False)])
def test_poll_is_suggested_below_70_percent_from_3_voters(lecturer, db, votes, suggested):
    concept(db, ended(db), [votes])
    assert ("poll" in by_kind(lecturer)) is suggested


def test_ordinary_or_unanswered_polls_are_not_evidence(lecturer, db):
    lecture = ended(db)
    ids = [concept(db, lecture, [[1, 1, 1]]) for _ in range(2)]
    db.get(models.Poll, ids[0]).correct_option = None
    db.get(models.Poll, ids[1]).is_concept = False
    db.commit()
    assert lecturer.get(NEXT).json()["suggestions"] == []


def test_practice_and_lost(lecturer, db):
    lecture = ended(db)
    poll = concept(db, lecture, [[0, 0, 0]], in_practice=True, slide=5)
    db.add(models.SlidePulse(session_id=lecture, slide=4, peak=6))
    db.add_all(models.PracticeAttempt(poll_id=poll, student_email=e, first_option=o, last_option=0, solved=True)
               for e, o in ((STUDENT, 1), (STUDENT2, 1)))
    db.commit()
    found = by_kind(lecturer)
    assert set(found) == {"lost"} and found["lost"]["source_id"] == f"{lecture}:4"
    assert found["lost"]["evidence"] == {"type": "lost", "peak": 6}
    db.add(models.PracticeAttempt(poll_id=poll, student_email=STUDENT3, first_option=0, last_option=0, solved=True))
    db.commit()
    assert by_kind(lecturer)["practice"]["evidence"] == {"type": "practice", "correct": 1, "students": 3}


def test_a_lost_slide_is_named_by_its_words(lecturer, db, monkeypatch):
    lecture, plain = ended(db, "Networks"), ended(db)
    monkeypatch.setattr(media, "slide_texts", lambda session: [
        "", " 2 \n\n What if   the stack is empty? \nmore", "7\n12", "x" * 300] if session == lecture else [])
    for slide in range(1, 6):
        db.add(models.SlidePulse(session_id=lecture, slide=slide, peak=3 + slide))
    db.add(models.SlidePulse(session_id=plain, slide=1, peak=3))
    db.commit()
    names = {(s["session_id"], s["slide"]): s["label"] for s in lecturer.get(NEXT).json()["suggestions"]}
    assert names == {(lecture, 1): "Slide 1 of Networks", (lecture, 2): "Slide 2: What if the stack is empty?",
                     (lecture, 3): "Slide 3 of Networks", (lecture, 4): f"Slide 4: {'x' * evidence.SLIDE_LABEL_LENGTH}…",
                     (lecture, 5): "Slide 5 of Networks", (plain, 1): f"Slide 1 of Lecture #{plain}"}


def test_a_lost_slide_prefers_its_title(lecturer, db):
    lecture = ended(db)
    media.remove(lecture)
    media.folder(lecture).mkdir(parents=True)
    (media.folder(lecture) / "slides.json").write_text('["DECK / PART 1. A key sentence."]')
    db.add(models.SlidePulse(session_id=lecture, slide=1, peak=3))
    db.commit()
    label = lambda: lecturer.get(NEXT).json()["suggestions"][0]["label"]
    try:
        assert label() == "Slide 1: DECK / PART 1. A key sentence."
        (media.folder(lecture) / "titles.json").write_text('["What if the stack is empty?"]')
        assert label() == "Slide 1: What if the stack is empty?"
    finally:
        media.remove(lecture)


def test_a_planned_topic_is_not_suggested_again(lecturer, student, student2, student3, db):
    def needs(topic):
        """The three students say they need this topic, and a lecture takes the preparation and ends."""
        prep = lecturer.put(PREP, json={"topics": [topic]}).json()["id"]
        for client in (student, student2, student3):
            client.post(PREP + "/answer", json={"prep_id": prep, "needs": [0]})
        lecture = lecturer.post("/api/sessions/start", json={"course_id": COURSE}).json()["session_id"]
        lecturer.post(f"/api/sessions/{lecture}/close", json={})
        return lecture

    labels = lambda: [(s["kind"], s["label"]) for s in lecturer.get(NEXT).json()["suggestions"]]
    old = ended(db)
    db.add(models.SlidePulse(session_id=old, slide=3, peak=4))
    db.commit()
    label = lecturer.get(NEXT).json()["suggestions"][0]["label"]
    item = lecturer.post(PLAN, json={"kind": "lost", "source_id": f"{old}:3", "label": label}).json()["id"]
    lecture = needs(label.upper().replace(" ", "  "))
    concept(db, lecture, [[1, 1, 1]], question="Asked from the plan", plan_item_id=item, in_practice=True)
    assert labels() == []  # open: the preparation and the question belong to this topic
    lecturer.patch(f"/api/plan/{item}", json={"done": True})
    assert labels() == []  # covered: the same evidence does not bring it back
    lecturer.patch(f"/api/plan/{item}", json={"done": True, "label": label})  # covered again changes nothing
    # A later class needs it again: that is new evidence. The old one stays quiet.
    again = needs(label)
    fresh = lecturer.get(NEXT).json()["suggestions"]
    assert [(s["kind"], s["label"], s["session_id"]) for s in fresh] == [("prep", label, again)]
    assert not {"at", "strength", "plan_item_id"} & set(fresh[0])
    lecturer.patch(f"/api/plan/{item}", json={"done": False})
    assert labels() == []


def test_only_the_last_five_ended_lectures_interleaved_and_at_most_12(lecturer, db):
    old = ended(db)
    question(db, old, me_too=50)
    recent = [ended(db) for _ in range(5)]
    for lecture in recent:
        question(db, lecture, message=f"q{lecture}")
        concept(db, lecture, [[1, 1, 1]])
        db.add(models.SlidePulse(session_id=lecture, slide=1, peak=3))
    db.add(models.Session(course_id=COURSE))  # the live lecture is not over yet
    db.commit()
    found = lecturer.get(NEXT).json()["suggestions"]
    assert len(found) == 12 and old not in {s["session_id"] for s in found}
    assert [s["kind"] for s in found[:4]] == ["question", "poll", "lost", "question"]


# ---- The plan ----
def test_plan_item_lifecycle(lecturer, db):
    lecture = ended(db)
    post = question(db, lecture, slide=3, me_too=1)
    body = {"kind": "question", "source_id": str(post), "label": "Explain recursion"}
    item = lecturer.post(PLAN, json=body).json()
    assert lecturer.post(PLAN, json=body).json() == {"id": item["id"], "already": True}
    data = lecturer.get(NEXT).json()
    assert data["suggestions"] == []
    assert data["plan"][0] == {
        "id": item["id"], "kind": "question", "label": "Explain recursion", "session_id": lecture,
        "lecture_title": f"Lecture #{lecture}", "slide": 3, "done": False,
        "evidence": {"type": "question", "me_too": 1, "status": "unanswered"}, "before": None, "now": None, "question": None, "last_time": None,
        "returned_in": None}
    own = lecturer.post(PLAN, json={"kind": "own", "label": " Exam tips "}).json()["id"]
    assert lecturer.patch(f"/api/plan/{own}", json={"done": True, "label": "Exam"}).json() == {
        "id": own, "label": "Exam", "done": True}
    assert [p["id"] for p in lecturer.get(NEXT).json()["plan"]] == [item["id"], own]
    assert [p["id"] for p in lecturer.get(f"/api/sessions/{lecture}/plan").json()["plan"]] == [item["id"]]
    assert lecturer.delete(f"/api/plan/{item['id']}").status_code == 200
    assert lecturer.delete(f"/api/plan/{item['id']}").status_code == 404
    assert len(lecturer.get(NEXT).json()["suggestions"]) == 1


def test_a_source_must_exist_in_this_course(lecturer, other_lecturer, db):
    other = other_lecturer.post("/api/courses", json={"title": "Other"}).json()["course_id"]
    lecture = ended(db, course=other)
    sources = {"question": question(db, lecture), "poll": concept(db, lecture, [[1, 1, 1]], in_practice=True)}
    sources["practice"], sources["lost"] = sources["poll"], f"{lecture}:1"
    db.add(models.SlidePulse(session_id=lecture, slide=1, peak=3))
    db.commit()
    prep = other_lecturer.put(f"/api/courses/{other}/prep", json={"topics": ["a"]}).json()
    sources["prep"] = f"{prep['id']}:0"
    for kind, source in sources.items():
        body = {"kind": kind, "source_id": str(source), "label": "x"}
        assert lecturer.post(PLAN, json=body).status_code == 404, kind
        assert other_lecturer.post(f"/api/courses/{other}/plan", json=body).status_code == 200, kind
    for body in ({"kind": "question", "label": "x"}, {"kind": "question", "source_id": "1 OR 1", "label": "x"},
                 {"kind": "own", "source_id": "1", "label": "x"}, {"kind": "own", "label": " "},
                 {"kind": "other", "label": "x"}, {"kind": "prep", "source_id": "9" * 40, "label": "x"}):
        assert lecturer.post(PLAN, json=body).status_code in (400, 404, 422), body


def test_before_and_now_come_from_the_question_asked_from_the_plan(lecturer, db):
    lecture = ended(db)
    source = concept(db, lecture, [[0, 1, 1, 1]])
    item = lecturer.post(PLAN, json={"kind": "poll", "source_id": str(source), "label": "Loops"}).json()["id"]

    def progress():
        plan = lecturer.get(NEXT).json()["plan"][0]
        return plan["before"], plan["now"]
    before = {"correct": 1, "voters": 4}
    assert progress() == (before, None)
    concept(db, lecture, [[0, 0, 0]])  # not linked to the plan
    assert progress() == (before, None)
    concept(db, lecture, [[0, 1, 1]], plan_item_id=item)
    newest = concept(db, lecture, [[0, 0, 1], [0, 0, 0, 0, 1]], plan_item_id=item)
    assert progress() == (before, {"correct": 4, "voters": 5, "both": {"voters": 3, "before": 2, "after": 3}})
    db.get(models.Poll, newest).is_active = True
    db.get(models.Session, lecture).is_active = True
    db.commit()
    assert progress()[1] == {"correct": 1, "voters": 3}  # an open vote is not a result
    concept(db, lecture, [[0, 0]], plan_item_id=item)
    assert progress()[1] == {"correct": None, "voters": None, "few": True}


def test_plan_says_in_which_lecture_a_topic_came_back(lecturer, db):
    marked = ended(db)
    item, asked = (lecturer.post(PLAN, json={"kind": "own", "label": label}).json()["id"] for label in ("Loops", "Trees"))

    def returned():
        return {topic["label"]: topic["returned_in"] for topic in lecturer.get(NEXT).json()["plan"]}
    assert returned() == {"Loops": None, "Trees": None}
    later = ended(db)
    lecturer.patch(f"/api/plan/{item}", json={"done": True})
    concept(db, marked, [[0, 0, 1]], plan_item_id=asked)
    ended(db)  # a lecture after the tick does not change where it was covered
    assert returned() == {"Loops": later, "Trees": marked}
    last = max(row.id for row in db.query(models.Session))
    lecturer.patch(f"/api/plan/{asked}", json={"done": True})  # asked in one lecture, and covered only in a later one
    assert returned()["Trees"] == last
    lecturer.patch(f"/api/plan/{item}", json={"done": False})
    assert returned()["Loops"] is None


def test_deleting_the_lecture_keeps_the_plan_label(lecturer, db):
    lecture = ended(db)
    post = question(db, lecture)
    lecturer.post(PLAN, json={"kind": "question", "source_id": str(post), "label": "Keep me"})
    assert lecturer.delete(f"/api/sessions/{lecture}").status_code == 200
    item = lecturer.get(NEXT).json()["plan"][0]
    assert (item["label"], item["session_id"], item["evidence"]) == ("Keep me", None, None)


# ---- Next steps ----
def test_day_one_is_empty(student, lecturer):
    assert student.get(STEPS).json() == {"steps": [], "prep": None, "explained": [], "promises": [], "resume": [], "lectures": {}}
    assert lecturer.get(NEXT).json() == {"prep": None, "plan": [], "suggestions": [], "promises": [], "parts": []}


def test_steps_in_order_with_only_my_own_data(lecturer, student, student2, db):
    past = ended(db, "Loops")
    live = models.Session(course_id=COURSE, title="Trees")
    db.add(live)
    today = date.today()

    def homework(title, days, **submission):
        a = models.Assignment(course_id=COURSE, title=title, due_date=(today + timedelta(days)).isoformat())
        if submission:
            a.submissions = [models.Submission(student_email=STUDENT, filename="a", stored_path="a", **submission)]
        db.add(a)
    revision = {"items": [{"text": "Fix"}], "due_date": None}
    homework("Late", -1)
    homework("Today", 0)
    homework("Later", 9)
    homework("Sent", -5, revision=None)
    homework("Revise", -5, revision=revision, final_grade_approved=True)
    homework("Sent again", -5, revision=revision, final_grade_approved=False)
    db.commit()
    lecturer.put(PREP, json={"goal": "Read"})
    question(db, past, replies=[LECTURER], message="Answered", slide=2)
    question(db, past, replies=[STUDENT], message="Only my own reply")
    question(db, past, replies=[LECTURER], message="Clear", asker_status="got_it")
    solved = concept(db, past, [[0]], in_practice=True)
    concept(db, past, [[0]], in_practice=True)
    concept(db, past, [[0]])
    db.add(models.PracticeAttempt(poll_id=solved, student_email=STUDENT, first_option=0, last_option=0, solved=True))
    db.add(models.AttendanceRecord(session_id=past, student_email=STUDENT, student_name="Noa"))
    db.add(models.Note(session_id=past, student_email=STUDENT, slide=1, text="secret"))
    db.commit()

    mine = student.get(STEPS).json()
    assert [(s["kind"], s["title"]) for s in mine["steps"]] == [
        ("live", "Trees"), ("revision", "Revise"), ("overdue", "Late"), ("prep", "Read"), ("due", "Today"),
        ("due", "Later"), ("confirm", "Answered"), ("practice", "Practice questions"), ("waiting", "Only my own reply")]
    assert mine["steps"][6]["slide"] == 2 and mine["steps"][7]["detail"] == "1 left to solve"
    assert mine["lectures"] == {
        str(past): {"checked_in": True, "notes": 1, "exception": None, "practice_done": 1, "practice_total": 2},
        str(live.id): {"checked_in": False, "notes": 0, "exception": None, "practice_done": 0, "practice_total": 0}}
    theirs = student2.get(STEPS).json()
    assert theirs["lectures"][str(past)] == {"checked_in": False, "notes": 0, "exception": None, "practice_done": 0, "practice_total": 2}
    assert "Answered" not in json.dumps(theirs["steps"]) and "secret" not in json.dumps(mine)


def test_missed_practice_is_a_private_step_until_it_is_solved(student, student2, db):
    lecture = ended(db, "Loops")
    polls = [concept(db, lecture, [[0]], question=f"Q{number}", in_practice=True, slide=number or None)
             for number in range(5)]
    missed = lambda client: [s for s in client.get(STEPS).json()["steps"] if s["kind"] == "missed"]
    answer = lambda poll, option: student.post(f"/api/practice/{poll}/answer", json={"option": option})
    assert missed(student) == []
    for poll in polls[:3]:
        answer(poll, 1)
    # The last two tried, each with everything the page needs to open the slide and come back.
    assert missed(student) == [
        {"kind": "missed", "title": f"Q{n}", "detail": f"Look at slide {n}, then try again",
         "target_type": "practice_question", "target_id": polls[n], "session_id": lecture, "slide": n,
         "poll_id": polls[n]} for n in (2, 1)]
    steps = student.get(STEPS).json()["steps"]
    assert (steps[-1]["kind"], steps[-1]["detail"]) == ("practice", "5 left to solve")
    assert "correct" not in json.dumps(steps)
    assert missed(student2) == [] and '"missed"' not in student2.get(STEPS).text
    student.post(f"/api/practice/{polls[2]}/reveal")
    assert missed(student)[0]["title"] == "Q2"  # reading the explanation is not solving
    answer(polls[2], 0)
    assert [(s["title"], s["detail"]) for s in missed(student)] == [
        ("Q1", "Look at slide 1, then try again"), ("Q0", "Look at the lecture, then try again")]
    answer(polls[3], 0), answer(polls[4], 0)
    assert student.get(STEPS).json()["steps"][-1]["kind"] == "missed"  # no general step that repeats these two
    answer(polls[0], 0), answer(polls[1], 0)
    assert student.get(STEPS).json()["steps"] == []


def test_roles_and_removed_student(lecturer, student, other_lecturer, outsider, db):
    prep = lecturer.put(PREP, json={"topics": ["a"]}).json()
    item = lecturer.post(PLAN, json={"kind": "own", "label": "x"}).json()["id"]
    lecture = ended(db)
    own = {"kind": "own", "label": "x"}
    for client in (student, other_lecturer, outsider):
        assert client.get(NEXT).status_code == 403
        assert client.put(PREP, json={"goal": "x"}).status_code == 403
        assert client.delete(PREP).status_code == 403
        assert client.post(PLAN, json=own).status_code == 403
        assert client.patch(f"/api/plan/{item}", json={"done": True}).status_code == 403
        assert client.delete(f"/api/plan/{item}").status_code == 403
        assert client.get(f"/api/sessions/{lecture}/plan").status_code == 403
    answer = {"prep_id": prep["id"], "needs": []}
    for client in (lecturer, other_lecturer, outsider):
        assert client.get(STEPS).status_code == 403
        assert client.post(PREP + "/answer", json=answer).status_code == 403
    lecturer.delete(f"/api/courses/{COURSE}/students/{STUDENT}")
    assert student.get(STEPS).status_code == 403
    assert student.post(PREP + "/answer", json=answer).status_code == 403


def test_a_prep_of_another_course_cannot_be_answered(other_lecturer, student):
    other = other_lecturer.post("/api/courses", json={"title": "Other"}).json()["course_id"]
    prep = other_lecturer.put(f"/api/courses/{other}/prep", json={"topics": ["a"]}).json()
    assert student.post(PREP + "/answer", json={"prep_id": prep["id"], "needs": []}).status_code == 404


def test_query_count_does_not_grow_and_reading_writes_nothing(lecturer, student, db):
    def fill(lectures):
        for _ in range(lectures):
            lecture = ended(db)
            poll = concept(db, lecture, [[1, 1, 1], [1, 1, 0]], in_practice=True)
            db.add(models.PracticeAttempt(poll_id=poll, student_email=STUDENT, first_option=1, last_option=1))
            post = question(db, lecture, me_too=2)
            question(db, lecture, replies=[LECTURER])
            db.add(models.SlidePulse(session_id=lecture, slide=1, peak=3))
            db.add(models.Prep(course_id=COURSE, goal="", topics=["a"], is_open=False, session_id=lecture))
            db.add(models.Assignment(course_id=COURSE, title="HW", due_date="2099-01-01"))
            db.commit()
            lecturer.post(PLAN, json={"kind": "question", "source_id": str(post), "label": "x"})
    fill(1)
    one = {url: count_queries(client, url) for client, url in ((student, STEPS), (lecturer, NEXT))}
    fill(19)
    for client, url in ((student, STEPS), (lecturer, NEXT)):
        many = count_queries(client, url)
        assert len(many) == len(one[url]) <= 26, (url, len(many), len(one[url]))
        assert not [s for s in many if s.split()[0] in ("INSERT", "UPDATE", "DELETE")]


def test_no_names_in_any_lecturer_payload(lecturer, db):
    lecture = ended(db)
    question(db, lecture, me_too=2)
    concept(db, lecture, [[1, 1, 1], [0, 1, 1]], in_practice=True)
    for item in lecturer.get(NEXT).json()["suggestions"]:
        lecturer.post(PLAN, json={key: item[key] for key in ("kind", "source_id", "label")})
    for url in (NEXT, f"/api/sessions/{lecture}/plan"):
        payload = lecturer.get(url)
        assert payload.json()["plan"] and not any(name in payload.text for name in (*NAMES, "student_", "email"))


def test_starting_a_lecture_closes_the_preparation(lecturer, student, db):
    prep = lecturer.put(f"/api/courses/{COURSE}/prep", json={"goal": "Read chapter 2", "topics": ["Stacks"]})
    assert prep.status_code == 200
    started = lecturer.post("/api/sessions/start", json={"course_id": COURSE}).json()["session_id"]
    row = db.query(models.Prep).one()
    assert (row.is_open, row.session_id) == (False, started)
    assert student.post(f"/api/courses/{COURSE}/prep/answer", json={"prep_id": row.id, "needs": [0]}).status_code == 409


def test_one_step_for_my_questions_that_nobody_answered(student, student2, lecturer, db):
    past = ended(db, "Loops")
    live = models.Session(course_id=COURSE)
    db.add(live)
    db.commit()
    waiting = lambda client: [s for s in client.get(STEPS).json()["steps"] if s["kind"] == "waiting"]
    question(db, live.id, message="Asked right now")
    question(db, past, replies=[LECTURER], message="Answered")
    question(db, past, email="student2@example.com", message="Of somebody else")
    assert waiting(student) == []
    first = question(db, past, message="First", slide=2)
    assert waiting(student) == [{"kind": "waiting", "title": "First", "detail": "Your question is still waiting for an answer",
                                 "target_type": "question", "target_id": past, "slide": 2, "post_id": first}]
    second = question(db, past, message="Second", replies=[STUDENT])  # my own words are not an answer
    assert [(s["title"], s["detail"]) for s in waiting(student)] == [
        ("Second", "2 of your questions are still waiting for an answer")]
    lecturer.post(f"/api/forum/{second}/promise", json={"on": True})  # listed as "Still to come from your lecturer"
    assert [s["post_id"] for s in waiting(student)] == [first]
    student2.post(f"/api/forum/{first}/replies", json={"message": "Because"})
    assert waiting(student) == [] and student.get(STEPS).json()["steps"][-1]["kind"] != "waiting"
