"""Questions, asker confirmation, ordinary polls and concept polls."""
import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from backend.classroom import live
from backend.core import database, models
from conftest import COURSE, LECTURER, STUDENT, STUDENT2


@pytest.fixture
def lecture(app):
    with database.SessionLocal.begin() as db:
        row = models.Session(course_id=COURSE, title="Trees", slide_count=3, slide=2)
        db.add(row)
        db.flush()
        return row.id


def change(session_id, **values):
    with database.SessionLocal.begin() as db:
        db.query(models.Session).filter_by(id=session_id).update(values)


def ask(client, lecture, message="Why?", **body):
    return client.post(f"/api/sessions/{lecture}/forum", json={"message": message, **body})


def forum(client, lecture):
    return client.get(f"/api/sessions/{lecture}/forum").json()


def new_poll(client, lecture, **body):
    return client.post(f"/api/sessions/{lecture}/polls", json={"question": "FIFO?", "options": ["Queue", "Stack"],
                                                               **body})


def polls(client, lecture):
    return client.get(f"/api/sessions/{lecture}/polls").json()


def vote(client, poll, option):
    return client.post(f"/api/polls/{poll}/vote", json={"option": option})


# ---- Questions ----
def test_question_cannot_point_at_a_slide_not_shown_yet(lecture, lecturer, student):
    refused = ask(student, lecture, slide=3)
    assert refused.status_code == 403 and refused.json()["detail"]["code"] == "NOT_SHOWN"
    assert ask(lecturer, lecture, slide=3).status_code == 200
    change(lecture, is_active=False)
    assert ask(student, lecture, slide=3).status_code == 200


def test_question_slide_is_validated_and_defaults_to_the_current_one(lecture, student, outsider):
    change(lecture, max_slide=3)
    assert ask(student, lecture).json()["slide"] == 2
    assert ask(student, lecture, slide=3).json()["slide"] == 3
    assert ask(student, lecture, slide=None).json()["slide"] is None
    for bad in (0, -1, 4):
        assert ask(student, lecture, slide=bad).status_code == 400
    assert ask(student, lecture, message="   ").status_code == 422
    assert ask(student, lecture, message="x" * 3001).status_code == 422
    assert ask(outsider, lecture).status_code == 403
    assert outsider.get(f"/api/sessions/{lecture}/forum").status_code == 403
    change(lecture, is_active=False)
    assert ask(student, lecture, slide=1).json()["slide"] == 1  # review after class
    assert ask(student, lecture).json()["slide"] is None
    change(lecture, slide_count=0)
    assert ask(student, lecture, slide=1).status_code == 400


def test_only_the_asker_confirms_and_a_new_answer_resets_it(lecture, lecturer, student, student2, db):
    post = ask(student, lecture).json()["id"]

    def status():
        return forum(student2, lecture)[0]["status"]

    def confirm(client, value):
        return client.post(f"/api/forum/{post}/status", json={"status": value}).status_code

    def reply(client, message="Because"):
        return client.post(f"/api/forum/{post}/replies", json={"message": message}).status_code

    assert status() == "unanswered" and confirm(student, "got_it") == 409
    reply(student, "More detail")  # the asker's own message is not an answer
    assert status() == "unanswered" and confirm(student, "got_it") == 409
    assert reply(lecturer) == 200 and status() == "not_confirmed"
    assert confirm(student2, "got_it") == confirm(lecturer, "got_it") == 403
    assert confirm(student, "solved") == 422
    assert confirm(student, "got_it") == 200 and status() == "got_it"
    reply(student, "Thanks")
    assert status() == "got_it"
    reply(student2, "Another view")
    assert status() == "not_confirmed"
    for _ in range(2):
        assert confirm(student, "unclear") == 200
    assert status() == "unclear"
    assert db.query(models.Notification).filter_by(kind="forum_unclear", recipient_email=LECTURER).count() == 1


def test_forum_shows_names_but_no_emails(lecture, lecturer, student, student2):
    post = ask(student, lecture).json()["id"]
    lecturer.post(f"/api/forum/{post}/replies", json={"message": "Because"})
    raw = student2.get(f"/api/sessions/{lecture}/forum").text
    assert "@" not in raw
    [item] = json.loads(raw)
    assert not item["mine"] and not item["is_lecturer"] and item["replies"][0]["is_lecturer"]
    assert forum(student, lecture)[0]["mine"] and item["created_at"].endswith("Z")


# ---- "Me too" ----
def me_too(client, post, on=True):
    return client.post(f"/api/forum/{post}/me-too", json={"on": on})


def test_me_too_counts_each_student_once(lecture, student, student2):
    post = ask(student, lecture).json()["id"]
    with ThreadPoolExecutor(8) as pool:
        replies = list(pool.map(lambda _: me_too(student2, post), range(16)))
    assert [(r.status_code, r.json()) for r in replies] == [(200, {"count": 1, "on": True})] * 16
    assert (forum(student2, lecture)[0]["me_too"], forum(student2, lecture)[0]["me_too_mine"]) == (1, True)
    assert (forum(student, lecture)[0]["me_too"], forum(student, lecture)[0]["me_too_mine"]) == (1, False)
    change(lecture, is_active=False)  # also works after class
    for _ in range(2):
        assert me_too(student2, post, False).json() == {"count": 0, "on": False}
    assert not forum(student2, lecture)[0]["me_too_mine"]


def test_me_too_is_for_other_enrolled_students(lecture, lecturer, student, student2, outsider, db):
    question, announcement = ask(student, lecture).json()["id"], ask(lecturer, lecture).json()["id"]
    for client in (student, lecturer, outsider):
        assert me_too(client, question).status_code == 403
    assert me_too(student2, announcement).status_code == 403
    assert me_too(student2, 999).status_code == 404
    assert db.query(models.QuestionSupport).count() == 0


def test_me_too_never_names_the_supporter(lecture, lecturer, student, student2, sign_in, db):
    post = ask(student, lecture).json()["id"]
    before = db.query(models.Notification).count()
    third = sign_in("student3@example.com")
    raw = me_too(student2, post).text
    with third.websocket_connect(f"/ws/sessions/{lecture}") as ws:
        raw += ws.receive_text() + ws.receive_text()
    for client in (third, student, lecturer):
        for path in ("forum", "unclear", "polls", "status"):
            raw += client.get(f"/api/sessions/{lecture}/{path}").text
        raw += client.get("/api/notifications").text
    assert '"me_too":1' in raw.replace(" ", "")
    assert "Omer" not in raw and "student2@" not in raw
    assert db.query(models.Notification).count() == before


def test_me_too_survives_reconnect_and_is_deleted_with_the_lecture(lecture, student, student2, db):
    post = ask(student, lecture).json()["id"]

    def join():
        with student.websocket_connect(f"/ws/sessions/{lecture}") as ws:
            ws.receive_json()
            return ws.receive_json()["forum_rev"], forum(student, lecture)[0]["me_too"]
    before = join()
    me_too(student2, post)
    after = join()
    assert after[0] != before[0] and (before[1], after[1]) == (0, 1)
    assert join() == after
    db.delete(db.get(models.Session, lecture))
    db.commit()
    assert db.query(models.QuestionSupport).count() == 0


def test_a_press_on_an_old_screen_never_undoes_a_vote(lecture, lecturer, student):
    """Two tabs: the second one still shows no choice, so its press means "choose", not "take back"."""
    poll = new_poll(lecturer, lecture, options=["A", "B", "C"], allow_multiple=True).json()["poll_id"]

    def press(option, chosen):
        return student.post(f"/api/polls/{poll}/vote", json={"option": option, "chosen": chosen}).json()["my_votes"]
    assert press(0, True) == [0]
    assert press(0, True) == [0]
    assert press(2, True) == [0, 2]
    assert press(0, False) == [2] and press(0, False) == [2]


def test_other_screens_of_the_same_student_follow_and_nobody_else(lecture, lecturer, student, student2):
    poll = new_poll(lecturer, lecture).json()["poll_id"]
    path = f"/ws/sessions/{lecture}"
    with student.websocket_connect(path) as mine, student2.websocket_connect(path) as other:
        for screen in (mine, other):
            screen.receive_json(), screen.receive_json()
        vote(student, poll, 1)
        student.post(f"/api/sessions/{lecture}/lost", json={"lost": True})
        seen = []
        while len([message for message in seen if message["type"] != "state"]) < 2:
            seen.append(mine.receive_json())
        assert [message for message in seen if message["type"] != "state"] == [
            {"type": "votes", "poll_id": poll, "my_votes": [1], "round": 1}, {"type": "lost", "lost": True, "slide": 2, "note": ""}]
        new_poll(lecturer, lecture, question="Last one?")
        while True:  # up to the last change, the other student gets the shared state only
            message = other.receive_json()
            assert message["type"] == "state"
            if any(item["question"] == "Last one?" for item in message["polls"]):
                break


# ---- Ordinary polls (Ex2 behaviour) ----
def test_ordinary_poll(lecture, lecturer, student, student2, outsider):
    assert new_poll(student, lecture).status_code == 403
    poll = new_poll(lecturer, lecture).json()["poll_id"]
    assert vote(student, poll, 0).json()["my_votes"] == [0]
    assert vote(student, poll, 1).json()["my_votes"] == [1]  # single choice: the new answer replaces the old one
    vote(student2, poll, 1)
    [view] = polls(student, lecture)
    assert view["results"] == [0, 2] and view["total_votes"] == 2 and view["my_votes"] == [1]
    assert not view["is_concept"] and view["first_results"] is None
    assert vote(lecturer, poll, 0).status_code == vote(outsider, poll, 0).status_code == 403
    assert vote(student, poll, 2).status_code == vote(student, poll, -1).status_code == 400
    assert vote(student, 999, 0).status_code == 404
    assert lecturer.post(f"/api/polls/{poll}/revote").status_code == 400
    assert student.post(f"/api/polls/{poll}/close").status_code == 403
    assert lecturer.post(f"/api/polls/{poll}/close").status_code == 200
    late = vote(student, poll, 0)
    assert late.status_code == 409 and late.json()["detail"]["code"] == "POLL_CLOSED"


def test_a_student_sees_the_results_only_after_voting(lecture, lecturer, student, student2):
    poll = new_poll(lecturer, lecture).json()["poll_id"]
    vote(student, poll, 0)

    def seen(client, email):
        """The page and the live screen must agree."""
        state = live.snapshot(lecture)
        [on_page], [on_screen] = polls(client, lecture), state.get(email, state["student"])["polls"]
        assert on_page["results"] == on_screen["results"] and on_page["total_votes"] == on_screen["total_votes"]
        return on_page["results"]
    assert seen(student, STUDENT) == [1, 0] and seen(student2, STUDENT2) is None
    state = live.snapshot(lecture)
    assert state["projector"]["polls"][0]["results"] is None and state["lecturer"]["polls"][0]["results"] == [1, 0]
    vote(student2, poll, 1)
    state = live.snapshot(lecture)
    assert seen(student2, STUDENT2) == [1, 1] and state[STUDENT] is state[STUDENT2]  # written once for both
    other = new_poll(lecturer, lecture).json()["poll_id"]
    assert [row["results"] for row in polls(student, lecture) if row["poll_id"] == other] == [None]
    lecturer.post(f"/api/polls/{poll}/close")
    lecturer.post(f"/api/polls/{other}/close")
    assert all(row["results"] for row in live.snapshot(lecture)["student"]["polls"])


def test_multiple_choice_toggles(lecture, lecturer, student):
    poll = new_poll(lecturer, lecture, options=["A", "B, with comma", "C"], allow_multiple=True).json()["poll_id"]
    vote(student, poll, 0)
    assert vote(student, poll, 1).json()["my_votes"] == [0, 1]
    [view] = polls(student, lecture)
    assert view["results"] == [1, 1, 0] and view["total_votes"] == 1
    assert vote(student, poll, 0).json()["my_votes"] == [1]


def test_poll_validation(lecture, lecturer):
    for bad in ({"options": ["A"]}, {"options": ["A", " "]}, {"question": " "}, {"options": ["A", "B" * 101]},
                {"options": [str(n) for n in range(13)]}, {"duration_minutes": 0}):
        assert new_poll(lecturer, lecture, **bad).status_code == 422, bad
    for bad in ({"options": ["A", "A "]}, {"correct_option": 0}, {"is_concept": True, "correct_option": 2},
                {"is_concept": True, "correct_option": -1}, {"is_concept": True, "allow_multiple": True}):
        assert new_poll(lecturer, lecture, **bad).status_code == 400, bad


def test_poll_after_the_lecture_has_a_deadline(lecture, lecturer, student, db):
    during = new_poll(lecturer, lecture).json()["poll_id"]
    change(lecture, is_active=False)
    assert vote(student, during, 0).status_code == 409
    assert new_poll(lecturer, lecture).status_code == 400
    assert new_poll(lecturer, lecture, is_concept=True, duration_minutes=5).status_code == 409
    after = new_poll(lecturer, lecture, duration_minutes=5).json()["poll_id"]
    assert [(poll["poll_id"], poll["slide"]) for poll in polls(lecturer, lecture)] == [(after, None), (during, 2)]
    assert vote(student, after, 0).status_code == 200
    db.get(models.Poll, after).closes_at = models.utcnow()
    db.commit()
    assert vote(student, after, 1).status_code == 409
    assert not polls(student, lecture)[0]["is_active"]


def test_poll_comments(lecture, lecturer, student, outsider, db):
    poll = new_poll(lecturer, lecture).json()["poll_id"]
    path = f"/api/polls/{poll}/comments"
    assert student.post(path, json={"message": "I think A"}).status_code == 200
    assert student.post(path, json={"message": "x" * 1501}).status_code == 422
    assert outsider.post(path, json={"message": "Hi"}).status_code == 403
    [comment] = polls(student, lecture)[0]["comments"]
    assert comment["name"] == "Noa Student" and "@" not in json.dumps(comment)
    assert db.query(models.Notification).filter_by(kind="poll_comment", recipient_email=LECTURER).count() == 1
    assert db.query(models.Notification).filter_by(kind="new_poll", recipient_email=STUDENT).count() == 1


# ---- Concept polls ----
def test_parallel_votes_count_once_per_student_and_round(lecture, lecturer, student):
    for allow_multiple in (False, True):
        poll = new_poll(lecturer, lecture, options=["A", "B", "C", "D"], allow_multiple=allow_multiple
                        ).json()["poll_id"]
        with ThreadPoolExecutor(12) as pool:
            codes = list(pool.map(lambda n, poll=poll: vote(student, poll, n % 4).status_code, range(24)))
        assert codes == [200] * 24
        view = polls(lecturer, lecture)[0]
        # Six taps on each option: an even number of toggles leaves nothing selected.
        assert (sum(view["results"]), view["total_votes"]) == ((0, 0) if allow_multiple else (1, 1))


def test_movement_shows_what_equal_totals_hide(lecture, lecturer, sign_in, db):
    """3 of 6 were right in both votes, and still four students changed their answer."""
    emails = [f"extra{number}@example.com" for number in range(7)]
    for email in emails:
        db.add_all([models.User(email=email, name="Extra", role="student"),
                    models.StudentCourse(student_email=email, course_id=COURSE)])
    db.commit()
    students = [sign_in(email) for email in emails]

    def play(first, second):
        poll = new_poll(lecturer, lecture, is_concept=True, correct_option=0).json()["poll_id"]
        for step, votes in (("revote", first), ("close", second)):
            for index, option in votes:
                vote(students[index], poll, option)
            assert polls(lecturer, lecture)[0]["movement"] is None  # nothing before the second vote is closed
            lecturer.post(f"/api/polls/{poll}/{step}")
        return polls(lecturer, lecture)[0]
    first, second = (list(enumerate(options)) for options in ((0, 0, 0, 1, 1, 1), (0, 1, 1, 0, 0, 1, 0)))
    view = play(first, second)  # the seventh student voted only once and is left out
    assert view["both_rounds"] == {"students": 6, "before_correct": 3, "after_correct": 3}
    assert view["movement"] == {"students": 6, "to_correct": 2, "to_wrong": 2, "stayed_correct": 1, "stayed_wrong": 1}
    assert "movement" not in polls(students[0], lecture)[0]
    state = live.snapshot(lecture)
    assert state["lecturer"]["polls"][0]["movement"] and "movement" not in str((state["student"], state["projector"]))
    small = play(first[:4], second[:4])
    assert small["both_rounds"] and small["movement"] is None  # four are too few for four groups


def test_both_rounds_compares_the_same_students(lecture, lecturer, sign_in, db):
    emails = [f"extra{number}@example.com" for number in range(4)]
    for email in emails:
        db.add_all([models.User(email=email, name="Extra", role="student"),
                    models.StudentCourse(student_email=email, course_id=COURSE)])
    db.commit()
    students = [sign_in(email) for email in emails]

    def play(first, second, **body):
        poll = new_poll(lecturer, lecture, is_concept=True, **{"correct_option": 0, **body}).json()["poll_id"]
        for index, option in first:
            vote(students[index], poll, option)
        lecturer.post(f"/api/polls/{poll}/revote")
        for index, option in second:
            vote(students[index], poll, option)
        for client in (lecturer, students[0]):
            assert polls(client, lecture)[0]["both_rounds"] is None  # still open
        lecturer.post(f"/api/polls/{poll}/close")
        views = [polls(client, lecture)[0]["both_rounds"] for client in (lecturer, students[0])]
        assert views[0] == views[1]
        return views[0]
    everyone = [(0, 1), (1, 1), (2, 0)]
    # Student 3 votes only in the second round and is left out.
    assert play(everyone, [(0, 0), (1, 0), (2, 1), (3, 0)]) == {"students": 3, "before_correct": 1, "after_correct": 2}
    assert play(everyone, [(0, 0), (1, 0), (3, 0)]) is None  # two students are too few
    assert play(everyone, everyone, correct_option=None) is None


def test_a_poll_keeps_its_slide_and_its_hidden_answer(lecture, lecturer, student):
    new_poll(lecturer, lecture, is_concept=True, correct_option=0)
    assert "correct_option" not in polls(student, lecture)[0] or polls(student, lecture)[0]["correct_option"] is None
    assert polls(lecturer, lecture)[0]["slide"] == 2
    lecturer.post(f"/api/polls/{polls(lecturer, lecture)[0]['poll_id']}/close")
    change(lecture, slide_count=0)
    new_poll(lecturer, lecture)
    assert polls(student, lecture)[0]["slide"] is None


SENTINEL = {"results": None, "first_results": None, "correct_option": None}


def test_concept_poll_hides_results_until_closed(lecture, lecturer, student, student2):
    poll = new_poll(lecturer, lecture, is_concept=True, correct_option=0).json()["poll_id"]
    early = lecturer.post(f"/api/polls/{poll}/revote")
    assert early.status_code == 409 and early.json()["detail"]["code"] == "NO_VOTES"  # nothing to discuss yet
    vote(student, poll, 1)
    vote(student2, poll, 0)

    def hidden():
        response = student.get(f"/api/sessions/{lecture}/polls")
        view = response.json()[0]
        assert SENTINEL.items() <= view.items()
        for name in ("results", "first_results", "correct_option"):
            assert f'"{name}":null' in response.text.replace(" ", "")
        return view

    view = hidden()
    assert view["total_votes"] == 2 and view["my_votes"] == [1]
    assert set(vote(student, poll, 1).json()) == {"my_votes", "round"}
    staff = polls(lecturer, lecture)[0]
    assert staff["results"] == [1, 1] and staff["correct_option"] == 0
    assert student.post(f"/api/polls/{poll}/revote").status_code == 403
    assert lecturer.post(f"/api/polls/{poll}/revote").json() == {"round": 2}
    assert lecturer.post(f"/api/polls/{poll}/revote").status_code == 409
    view = hidden()
    assert view["round"] == 2 and view["total_votes"] == 0 and view["my_votes"] == [] and view["first_total_votes"] == 2
    assert vote(student, poll, 0).json() == {"my_votes": [0], "round": 2}
    hidden()
    lecturer.post(f"/api/polls/{poll}/close")
    view = polls(student, lecture)[0]
    assert view["results"] == [1, 0] and view["first_results"] == [1, 1] and view["correct_option"] == 0
    assert view["total_votes"] == 1 and view["first_total_votes"] == 2


def test_a_concept_question_is_the_only_open_vote(lecturer, lecture):
    url = f"/api/sessions/{lecture}/polls"
    question = {"question": "Which one?", "options": ["a", "b"], "is_concept": True, "correct_option": 0}
    first = lecturer.post(url, json=question).json()["poll_id"]
    second = lecturer.post(url, json=question)
    assert (second.status_code, second.json()["detail"]["code"]) == (409, "POLL_OPEN")
    assert lecturer.post(url, json={"question": "Break?", "options": ["yes", "no"]}).status_code == 409
    assert lecturer.post(f"/api/polls/{first}/close").status_code == 200
    assert lecturer.post(url, json=question).status_code == 200
