"""Check this slide: students are lost, one question, an explanation, a second vote, and what the lecturer decided."""
from concurrent.futures import ThreadPoolExecutor

import pytest

from backend.classroom import live
from backend.core import config, models
from conftest import COURSE, STUDENT
from test_attendance import error_code

DECK = config.EXAMPLES / "demo.pdf"
QUESTION = {"question": "Which slide does a phone show when it is back?", "options": ["The first one", "The one on the board"],
            "correct_option": 1}
PLANNED = {"kind": "question", "title": "Waiting plan question", "minutes": 5, "options": ["4", "5"], "correct_option": 0}
SECRET = ("checks", "can_check", "lost_count", "decision", "explained_at", "movement", "to_explain")  # only on the lecturer's screen


@pytest.fixture(autouse=True)
def fresh_signals():
    for memory in (live._lost, live._ready, live._resets):
        memory.clear()  # a new test database starts again from lecture 1


@pytest.fixture
def group(sign_in, student, student2):
    return [student, student2, sign_in("student3@example.com")]


@pytest.fixture
def slides(lecturer, lecture):
    answer = lecturer.post(f"/api/sessions/{lecture}/slides", files={"file": ("d.pdf", DECK.read_bytes(), "application/pdf")})
    assert answer.status_code == 200 and answer.json()["slide_count"] >= 3
    go(lecturer, lecture, 2)
    return lecture


def go(lecturer, lecture, slide):
    assert lecturer.post(f"/api/sessions/{lecture}/slide", json={"slide": slide}).status_code == 200


def press(people, lecture, lost=True):
    for person in people:
        assert person.post(f"/api/sessions/{lecture}/lost", json={"lost": lost}).status_code == 200


def ask(lecturer, lecture, slide=2, **change):
    return lecturer.post(f"/api/sessions/{lecture}/check", json={"slide": slide, **QUESTION, **change})


def step(client, poll, action, **body):
    return client.post(f"/api/checks/{poll}/{action}", json=body)


def vote(people, poll, options, **extra):
    for person, option in zip(people, options):
        answer = person.post(f"/api/polls/{poll}/vote", json={"option": option, **extra})
        assert answer.status_code == 200, answer.text


def screen(client, lecture, view=""):
    with client.websocket_connect(f"/ws/sessions/{lecture}{view}") as socket:
        socket.receive_json()
        return socket.receive_json()


@pytest.fixture
def opened(lecturer, slides, group):
    press(group, slides)
    answer = ask(lecturer, slides)
    assert answer.status_code == 200, answer.text
    return slides, answer.json()["poll_id"]


def finish(lecturer, group, poll, first=(0, 0, 1), second=(1, 1, 0)):
    vote(group, poll, first)
    assert step(lecturer, poll, "explain").status_code == 200
    assert lecturer.post(f"/api/polls/{poll}/revote").status_code == 200
    vote(group, poll, second)
    assert lecturer.post(f"/api/polls/{poll}/close").status_code == 200


# ---- The whole way ----
def test_from_lost_to_clear(lecturer, group, opened):
    lecture, poll = opened
    check = screen(lecturer, lecture)["checks"][0]
    assert (check["slide"], check["stage"], check["lost"], check["voted"], check["first"]) == (2, "first", 3, 0, None)
    vote(group, poll, (0, 0, 1))
    assert step(lecturer, poll, "explain").json()["first"] == {"correct": 1, "voters": 3}
    lecturer.post(f"/api/polls/{poll}/revote")
    vote(group, poll, (1, 1, 1))
    assert screen(lecturer, lecture)["checks"][0]["stage"] == "second"
    lecturer.post(f"/api/polls/{poll}/close")
    check = screen(lecturer, lecture)["checks"][0]
    assert check["stage"] == "result" and check["both"] == {"students": 3, "before_correct": 1, "after_correct": 3}
    assert step(lecturer, poll, "decide", decision="clear").json()["decision"] == "clear"
    assert step(lecturer, poll, "decide", decision="clear").status_code == 200  # a second click
    assert error_code(step(lecturer, poll, "decide", decision="next")) == (409, "DECIDED")


def test_the_button_waits_for_three_and_stays_until_the_slide_changes(lecturer, group, slides):
    press(group[:2], slides)
    assert screen(lecturer, slides)["can_check"] is False
    assert error_code(ask(lecturer, slides)) == (409, "NOT_LOST")
    press(group[2:], slides)
    assert screen(lecturer, slides)["can_check"] is True
    press(group[:2], slides, lost=False)
    assert screen(lecturer, slides)["can_check"] is True  # it does not run away from the pointer
    assert ask(lecturer, slides).json()["lost"] is None  # fewer than 3 by now: that small number is not kept
    go(lecturer, slides, 3)
    assert screen(lecturer, slides)["can_check"] is False


def test_the_first_vote_closes_without_the_answer(lecturer, student, opened):
    lecture, poll = opened
    vote([student], poll, (0,))
    step(lecturer, poll, "explain")
    refused = student.post(f"/api/polls/{poll}/vote", json={"option": 1, "round": 1})
    assert error_code(refused) == (409, "VOTE_PAUSED")
    for view in (screen(student, lecture), screen(lecturer, lecture, "?view=projector")):
        assert view["polls"][0]["pause"] == "now" and view["polls"][0]["is_active"]
        assert view["polls"][0]["correct_option"] is None and view["polls"][0]["results"] is None
    assert student.post(f"/api/polls/{poll}/comments", json={"message": "It is 1"}).status_code == 409
    lecturer.post(f"/api/polls/{poll}/revote")
    assert screen(student, lecture)["polls"][0]["round"] == 2  # a phone that comes back late is in this round
    assert screen(student, lecture)["polls"][0]["pause"] == "over"
    assert error_code(student.post(f"/api/polls/{poll}/vote", json={"option": 1, "round": 1})) == (409, "ROUND_CHANGED")
    assert step(lecturer, poll, "explain").status_code == 409


def test_a_vote_without_voters_simply_closes(lecturer, opened):
    lecture, poll = opened
    check = step(lecturer, poll, "explain").json()
    assert (check["stage"], check["first"], check["both"]) == ("result", None, None)
    assert step(lecturer, poll, "decide", decision="clear").status_code == 200


def test_fewer_than_three_who_voted_twice_are_not_compared(lecturer, group, opened):
    lecture, poll = opened
    vote(group, poll, (0, 0, 1))
    step(lecturer, poll, "explain")
    lecturer.post(f"/api/polls/{poll}/revote")
    vote(group[:2], poll, (1, 1))
    lecturer.post(f"/api/polls/{poll}/close")
    assert screen(lecturer, lecture)["checks"][0]["both"] is None


# ---- Refusals ----
def test_who_may_check_and_when(lecturer, student, outsider, other_lecturer, slides, group):
    press(group, slides)
    assert ask(lecturer, 999).status_code == 404
    for person in (student, outsider, other_lecturer):
        assert ask(person, slides).status_code == 403
    poll = ask(lecturer, slides).json()["poll_id"]
    for person in (student, outsider, other_lecturer):
        assert step(person, poll, "explain").status_code == step(person, poll, "decide", decision="clear").status_code == 403
    assert step(lecturer, 999, "explain").status_code == 404
    assert error_code(step(lecturer, poll, "decide", decision="clear")) == (409, "POLL_OPEN")
    lecturer.post(f"/api/sessions/{slides}/close", json={})
    for answer in (ask(lecturer, slides), step(lecturer, poll, "explain"), step(lecturer, poll, "decide", decision="clear")):
        assert error_code(answer) == (409, "ENDED")


def test_an_ordinary_poll_is_not_a_check(lecturer, lecture):
    poll = lecturer.post(f"/api/sessions/{lecture}/polls", json={"question": "Q", "options": ["a", "b"]}).json()["poll_id"]
    assert step(lecturer, poll, "explain").status_code == 404
    assert screen(lecturer, lecture)["checks"] == [] and screen(lecturer, lecture)["polls"][0]["slide"] is None


def test_a_correct_answer_and_slides_are_needed(lecturer, group, lecture):
    press(group, lecture)
    assert screen(lecturer, lecture)["can_check"] is False
    assert error_code(ask(lecturer, lecture, slide=1)) == (409, "NO_SLIDES")
    for change in ({"correct_option": None}, {"options": ["one"]}, {"question": "  "}):
        assert ask(lecturer, lecture, **change).status_code == 422


def test_wrong_options_open_nothing(lecturer, group, slides):
    press(group, slides)
    assert ask(lecturer, slides, options=["same", "same"]).status_code == 400
    assert ask(lecturer, slides, correct_option=2).status_code == 400
    assert screen(lecturer, slides)["polls"] == []


def test_the_question_belongs_to_the_slide_on_the_screen(lecturer, group, slides):
    press(group, slides)
    go(lecturer, slides, 3)
    refused = ask(lecturer, slides, slide=2)
    assert error_code(refused) == (409, "SLIDE_CHANGED") and "slide 3" in refused.json()["detail"]["message"]
    go(lecturer, slides, 2)
    poll = ask(lecturer, slides, slide=2).json()["poll_id"]  # three were lost here before
    go(lecturer, slides, 3)
    assert screen(lecturer, slides)["checks"][0] == {**screen(lecturer, slides)["checks"][0], "slide": 2, "poll_id": poll}


# ---- One vote at a time ----
def test_a_check_and_other_votes_are_never_open_together(lecturer, group, slides):
    press(group, slides)
    part = lecturer.post(f"/api/courses/{COURSE}/parts", json={**PLANNED, "session_id": slides}).json()["id"]
    path = f"/api/sessions/{slides}/polls"
    plain = lecturer.post(path, json={"question": "Break?", "options": ["Yes", "No"]}).json()["poll_id"]
    assert error_code(ask(lecturer, slides)) == (409, "POLL_OPEN")
    assert error_code(lecturer.post(f"/api/parts/{part}/start")) == (409, "POLL_OPEN")
    assert lecturer.get(f"/api/sessions/{slides}/parts").json()["parts"][-1]["status"] == "planned"  # nothing half started
    lecturer.post(f"/api/polls/{plain}/close")
    assert lecturer.post(f"/api/parts/{part}/start").status_code == 200
    assert error_code(ask(lecturer, slides)) == (409, "POLL_OPEN")
    assert error_code(lecturer.post(path, json={"question": "Q", "options": ["a", "b"]})) == (409, "POLL_OPEN")
    lecturer.post(f"/api/parts/{part}/end")
    assert ask(lecturer, slides).status_code == 200


def test_two_windows_open_one_vote(lecturer, group, slides, db):
    press(group, slides)
    with ThreadPoolExecutor(6) as pool:
        answers = list(pool.map(lambda _: ask(lecturer, slides).status_code, range(6)))
    assert sorted(answers) == [200] + [409] * 5
    assert db.query(models.Poll).filter_by(session_id=slides).count() == db.query(models.SlideCheck).count() == 1


def test_an_ad_hoc_and_a_planned_question_race_for_one_place(lecturer, slides, db):
    part = lecturer.post(f"/api/courses/{COURSE}/parts", json={**PLANNED, "session_id": slides}).json()["id"]
    calls = [lambda: lecturer.post(f"/api/parts/{part}/start"),
             lambda: lecturer.post(f"/api/sessions/{slides}/polls", json={"question": "Q", "options": ["a", "b"]})]
    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(lambda call: call().status_code, calls)) == [200, 409]
    assert db.query(models.Poll).filter_by(session_id=slides, is_active=True).count() == 1


def test_a_question_of_the_plan_is_asked_and_leaves_the_plan(lecturer, group, slides):
    press(group, slides)
    part = lecturer.post(f"/api/courses/{COURSE}/parts", json={**PLANNED, "session_id": slides}).json()["id"]
    body = {"question": PLANNED["title"], "options": PLANNED["options"], "correct_option": 0, "part_id": part}
    poll = ask(lecturer, slides, **body).json()["poll_id"]
    shown = lecturer.get(f"/api/sessions/{slides}/parts").json()["parts"][0]
    assert (shown["status"], shown["poll_id"], shown["slide"]) == ("current", poll, 2)
    vote(group, poll, (0, 0, 1))
    lecturer.post(f"/api/polls/{poll}/close")
    step(lecturer, poll, "decide", decision="clear")
    assert lecturer.get(f"/api/sessions/{slides}/parts").json()["parts"][0]["status"] == "done"
    assert error_code(ask(lecturer, slides, **body)) == (409, "PART_STARTED")
    assert ask(lecturer, slides, **{**body, "part_id": 999}).status_code == 404


# ---- What the lecturer decided ----
def test_clear_now_resets_the_signals_and_the_phones(lecturer, group, opened):
    lecture, poll = opened
    finish(lecturer, group, poll)
    before = screen(group[0], lecture)["signal_rev"]
    step(lecturer, poll, "decide", decision="clear")
    state = screen(lecturer, lecture)
    assert state["lost_count"] == 0 and state["can_check"] is False
    assert screen(group[0], lecture)["signal_rev"] != before
    with group[0].websocket_connect(f"/ws/sessions/{lecture}") as phone:
        assert phone.receive_json()["lost"] is False
    press(group[:1], lecture)
    step(lecturer, poll, "decide", decision="clear")  # a repeated click does not clear newer signals
    assert screen(lecturer, lecture)["lost_count"] == 1
    lecturer.post(f"/api/sessions/{lecture}/close", json={})
    heat = lecturer.get(f"/api/sessions/{lecture}/question-heatmap").json()["slides"][1]
    assert heat["lost_peak"] == 3 and heat["check"]["decision"] == "clear" and heat["check"]["both"]["before_correct"] == 1


def test_clear_now_leaves_the_signals_of_another_slide(lecturer, group, opened):
    lecture, poll = opened
    finish(lecturer, group, poll)
    go(lecturer, lecture, 3)
    press(group, lecture)
    step(lecturer, poll, "decide", decision="clear")
    state = screen(lecturer, lecture)
    assert state["lost_count"] == 3 and state["can_check"] is True


def test_bring_back_uses_the_plan_once(lecturer, group, opened):
    lecture, poll = opened
    finish(lecturer, group, poll)
    step(lecturer, poll, "decide", decision="next")
    step(lecturer, poll, "decide", decision="next")
    assert screen(lecturer, lecture)["lost_count"] == 3
    lecturer.post(f"/api/sessions/{lecture}/close", json={})
    page = lecturer.get(f"/api/courses/{COURSE}/next-class").json()
    [topic] = page["plan"]
    assert (topic["kind"], topic["slide"], topic["evidence"]["check"]["decision"]) == ("lost", 2, "next")
    assert topic["evidence"]["check"]["both"] == {"students": 3, "before_correct": 1, "after_correct": 2}
    assert [item for item in page["suggestions"] if item["session_id"] == lecture] == []
    same = {"kind": "lost", "source_id": f"{lecture}:2", "label": "x"}
    assert lecturer.post(f"/api/courses/{COURSE}/plan", json=same).json() == {"id": topic["id"], "already": True}


def test_a_slide_that_already_waits_is_not_planned_twice(lecturer, group, opened, db):
    lecture, poll = opened
    same = {"kind": "lost", "source_id": f"{lecture}:2", "label": "My words"}
    lecturer.post(f"/api/courses/{COURSE}/plan", json=same)
    lecturer.post(f"/api/polls/{poll}/close")
    step(lecturer, poll, "decide", decision="next")
    assert [item.label for item in db.query(models.PlanItem).filter_by(course_id=COURSE)] == ["My words"]


def again(lecturer, group, lecture, decision, options=(0, 0, 1)):
    """One more check of slide 2, without a second vote, and its decision."""
    press(group, lecture)
    poll = ask(lecturer, lecture).json()["poll_id"]
    vote(group, poll, options)
    lecturer.post(f"/api/polls/{poll}/close")
    return step(lecturer, poll, "decide", decision=decision).json()


def waiting_topics(lecturer):
    return [item for item in lecturer.get(f"/api/courses/{COURSE}/next-class").json()["plan"] if not item["done"]]


def test_clear_takes_the_topic_off_the_plan(lecturer, group, slides):
    assert again(lecturer, group, slides, "next")["topic"] is None
    assert len(waiting_topics(lecturer)) == 1
    assert again(lecturer, group, slides, "clear")["topic"] == "removed"
    assert waiting_topics(lecturer) == []
    assert again(lecturer, group, slides, "clear")["topic"] is None
    again(lecturer, group, slides, "next")
    assert [item["evidence"]["check"]["decision"] for item in waiting_topics(lecturer)] == ["next"]


@pytest.mark.parametrize("change", ["edited", "asked", "taught"])
def test_clear_keeps_a_topic_the_lecturer_worked_on(lecturer, group, slides, db, change):
    again(lecturer, group, slides, "next")
    [topic] = waiting_topics(lecturer)
    if change == "asked":
        poll = lecturer.post(f"/api/sessions/{slides}/polls", json={"question": "Q", "options": ["a", "b"], "plan_item_id": topic["id"]}).json()
        lecturer.post(f"/api/polls/{poll['poll_id']}/close")
    else:
        lecturer.patch(f"/api/plan/{topic['id']}", json={"label": "My words"} if change == "edited" else {"done": True})
    assert again(lecturer, group, slides, "clear")["topic"] == (None if change == "taught" else "kept")
    assert db.get(models.PlanItem, topic["id"]).done is (change == "taught")


def test_the_same_title_in_the_next_lecture_shows_the_new_result(lecturer, group, slides):
    again(lecturer, group, slides, "next")
    lecturer.post(f"/api/sessions/{slides}/close", json={})
    second = lecturer.post("/api/sessions/start", json={"course_id": COURSE}).json()["session_id"]
    lecturer.post(f"/api/sessions/{second}/slides", files={"file": ("d.pdf", DECK.read_bytes(), "application/pdf")})
    go(lecturer, second, 2)
    again(lecturer, group, second, "next", options=(1, 1, 1))
    [topic] = waiting_topics(lecturer)
    assert topic["session_id"] == second and topic["evidence"]["check"]["first"] == {"correct": 3, "voters": 3}
    assert again(lecturer, group, second, "clear")["topic"] == "removed"


# ---- The check and the class plan ----
def test_a_part_waits_for_the_check(lecturer, group, slides):
    parts = [lecturer.post(f"/api/courses/{COURSE}/parts", json={"kind": "task", "title": title, "minutes": 5, "session_id": slides}).json()["id"]
             for title in ("Second", "First")]
    press(group, slides)
    poll = ask(lecturer, slides).json()["poll_id"]
    vote(group, poll, (0, 0, 1))
    now = {"kind": "task", "title": "Now", "minutes": 5, "session_id": slides, "start": True}
    for _ in ("voting", "explaining", "second vote"):
        assert error_code(lecturer.post(f"/api/parts/{parts[0]}/start")) == (409, "CHECK_OPEN")
        assert error_code(lecturer.post(f"/api/courses/{COURSE}/parts", json=now)) == (409, "CHECK_OPEN")
        assert screen(group[0], slides)["polls"][0]["correct_option"] is None
        if _ == "voting":
            step(lecturer, poll, "explain")
        elif _ == "explaining":
            assert lecturer.post(f"/api/polls/{poll}/revote").status_code == 200
    assert {part["status"] for part in lecturer.get(f"/api/sessions/{slides}/parts").json()["parts"]} == {"planned"}
    lecturer.post(f"/api/polls/{poll}/close")
    assert lecturer.post(f"/api/parts/{parts[0]}/start").status_code == 200


def test_a_check_from_the_plan_is_not_closed_by_the_plan(lecturer, group, slides):
    press(group, slides)
    part = lecturer.post(f"/api/courses/{COURSE}/parts", json={**PLANNED, "session_id": slides}).json()["id"]
    poll = ask(lecturer, slides, question=PLANNED["title"], options=PLANNED["options"], correct_option=0, part_id=part).json()["poll_id"]
    vote(group, poll, (0, 0, 1))
    step(lecturer, poll, "explain")
    assert error_code(lecturer.post(f"/api/parts/{part}/end")) == (409, "CHECK_OPEN")
    assert lecturer.post(f"/api/polls/{poll}/revote").status_code == 200


@pytest.mark.parametrize("kind", ["task", "break"])
def test_a_check_does_not_end_a_task(lecturer, group, slides, kind):
    press(group, slides)
    running = lecturer.post(f"/api/courses/{COURSE}/parts", json={"kind": kind, "title": "T", "minutes": 5, "session_id": slides, "start": True}).json()["id"]
    part = lecturer.post(f"/api/courses/{COURSE}/parts", json={**PLANNED, "session_id": slides}).json()["id"]
    assert error_code(ask(lecturer, slides)) == error_code(ask(lecturer, slides, part_id=part)) == (409, "TASK_RUNNING")
    assert screen(lecturer, slides)["part"]["id"] == running
    lecturer.post(f"/api/parts/{running}/end")
    assert ask(lecturer, slides).status_code == 200


def test_the_lecturer_sees_what_to_explain(lecturer, group, sign_in, opened):
    lecture, poll = opened
    vote(group, poll, (0, 0, 1))
    about = step(lecturer, poll, "explain").json()["to_explain"]
    assert about == {"correct": QUESTION["options"][1], "wrong": [QUESTION["options"][0]], "count": 2}
    lecturer.post(f"/api/polls/{poll}/revote")
    assert screen(lecturer, lecture)["checks"][0]["to_explain"] is None


def test_two_voters_are_not_described(lecturer, group, opened):
    vote(group[:2], opened[1], (0, 0))
    about = step(lecturer, opened[1], "explain").json()["to_explain"]
    assert about == {"correct": QUESTION["options"][1], "wrong": None, "count": None}


def test_the_suggestion_tells_the_whole_story_once(lecturer, group, opened):
    lecture, poll = opened
    finish(lecturer, group, poll, second=(0, 0, 1))
    lecturer.post(f"/api/sessions/{lecture}/close", json={})
    found = [item for item in lecturer.get(f"/api/courses/{COURSE}/next-class").json()["suggestions"] if item["session_id"] == lecture]
    assert [item["kind"] for item in found] == ["lost"]  # not again as a hard poll
    check = found[0]["evidence"]["check"]
    assert check["lost"] == 3 and check["decision"] is None and check["both"]["after_correct"] == 1


def test_a_lecture_that_ends_midway_keeps_the_first_vote(lecturer, student, group, opened):
    lecture, poll = opened
    vote(group, poll, (0, 0, 1))
    step(lecturer, poll, "explain")
    lecturer.post(f"/api/sessions/{lecture}/close", json={})
    assert student.post(f"/api/polls/{poll}/vote", json={"option": 1}).status_code == 409
    check = lecturer.get(f"/api/sessions/{lecture}/question-heatmap").json()["slides"][1]["check"]
    assert (check["stage"], check["first"], check["both"], check["decision"]) == ("result", {"correct": 1, "voters": 3}, None, None)


def test_older_lectures_have_no_check(lecturer, group, slides):
    press(group, slides)
    lecturer.post(f"/api/sessions/{slides}/close", json={})
    heat = lecturer.get(f"/api/sessions/{slides}/question-heatmap").json()["slides"][1]
    assert heat["lost_peak"] == 3 and heat["check"] is None
    [item] = [s for s in lecturer.get(f"/api/courses/{COURSE}/next-class").json()["suggestions"] if s["session_id"] == slides]
    assert item["evidence"] == {"type": "lost", "peak": 3}


# ---- Nothing leaks ----
@pytest.mark.parametrize("stage", ["first", "explain", "second", "result", "decided"])
def test_students_and_the_projector_never_see_the_check(lecturer, group, opened, stage):
    lecture, poll = opened
    lecturer.post(f"/api/courses/{COURSE}/parts", json={**PLANNED, "session_id": lecture})
    steps = [lambda: vote(group, poll, (0, 0, 1)), lambda: step(lecturer, poll, "explain"),
             lambda: lecturer.post(f"/api/polls/{poll}/revote"), lambda: vote(group, poll, (1, 1, 1)),
             lambda: lecturer.post(f"/api/polls/{poll}/close"), lambda: step(lecturer, poll, "decide", decision="clear")]
    for action in steps[:{"first": 1, "explain": 2, "second": 4, "result": 5, "decided": 6}[stage]]:
        action()
    phone, board = screen(group[0], lecture), screen(lecturer, lecture, "?view=projector")
    routes = [group[0].get(f"/api/sessions/{lecture}/{name}").json() for name in ("polls", "parts", "question-heatmap")]
    for payload in (phone, board, *routes):
        text = str(payload)
        for name in (*SECRET, PLANNED["title"], "lost_peak", "'lost'", "'peak'"):
            assert name not in text, (name, text)
    polls = [phone["polls"][0], board["polls"][0], routes[0][0]]
    for seen in polls:
        assert seen["slide"] == 2
        if stage in ("first", "explain", "second"):
            assert [seen[name] for name in ("correct_option", "results", "first_results", "both_rounds")] == [None] * 4
        else:
            assert seen["correct_option"] == 1


def test_the_table_and_the_lecturer_hold_no_names(lecturer, opened, db, caplog):
    lecture, poll = opened
    row = db.get(models.SlideCheck, poll)
    stored = {column.name: getattr(row, column.name) for column in models.SlideCheck.__table__.columns}
    assert stored == {"poll_id": poll, "lost": 3, "explained_at": None, "decision": None, "decided_at": None}
    state = screen(lecturer, lecture)
    for text in (str(state["checks"]), str(state["can_check"]), caplog.text, ask(lecturer, lecture).text):
        assert "example.com" not in text and live.pulse_id(lecture, STUDENT).hex() not in text


def test_deleting_the_lecture_deletes_the_check(lecturer, opened, db):
    lecture, _ = opened
    lecturer.post(f"/api/sessions/{lecture}/close", json={})
    assert lecturer.delete(f"/api/sessions/{lecture}").status_code == 200
    assert db.query(models.SlideCheck).count() == 0


def test_deleting_the_course_deletes_the_check(lecturer, opened, db):
    lecture, _ = opened
    lecturer.post(f"/api/sessions/{lecture}/close", json={})
    assert lecturer.delete(f"/api/courses/{COURSE}").status_code == 200
    assert db.query(models.SlideCheck).count() == 0


@pytest.mark.parametrize("way", ["part", "poll"])
def test_the_same_question_comes_back_with_the_topic_and_is_compared(lecturer, group, opened, way):
    """A hard slide returns in the next class with its question. The plan shows last time and now, and students see neither."""
    lecture, poll = opened
    vote(group, poll, [0, 0, 1])
    lecturer.post(f"/api/polls/{poll}/close")
    step(lecturer, poll, "decide", decision="next")
    lecturer.post(f"/api/sessions/{lecture}/close", json={"approve_mismatch": True})
    topic = lecturer.get(f"/api/courses/{COURSE}/next-class").json()["plan"][-1]
    assert topic["question"] == QUESTION and topic["now"] is None and topic["last_time"] is None
    question = topic["question"]
    if way == "part":  # the evening before, as a part of the class
        body = {"kind": "question", "title": question["question"], "options": question["options"],
                "correct_option": question["correct_option"], "minutes": 5}
        part = lecturer.post(f"/api/courses/{COURSE}/parts", json=body).json()["id"]
    new = lecturer.post("/api/sessions/start", json={"course_id": COURSE}).json()["session_id"]
    if way == "part":
        lecturer.post(f"/api/parts/{part}/start")
        again = screen(lecturer, new)["polls"][0]["poll_id"]
    else:
        again = lecturer.post(f"/api/sessions/{new}/polls", json={**question, "is_concept": True, "plan_item_id": topic["id"]}).json()["poll_id"]
    assert "last_time" not in str(screen(group[0], new)) and "correct_option\": 1" not in str(screen(group[0], new))
    vote(group, again, [1, 1, 0])
    lecturer.post(f"/api/polls/{again}/close")
    row = next(item for item in lecturer.get(f"/api/sessions/{new}/plan").json()["plan"] if item["id"] == topic["id"])
    assert (row["last_time"]["correct"], row["now"]["correct"], row["now"]["voters"]) == (1, 2, 3)


def test_first_votes_are_compared_when_few_voted_twice(lecturer, group, opened):
    """Fewer than 3 voted in both rounds, so the second vote is never shown as if it were the first one."""
    lecture, poll = opened
    vote(group, poll, [0, 0, 1])
    lecturer.post(f"/api/polls/{poll}/close")
    step(lecturer, poll, "decide", decision="next")
    lecturer.post(f"/api/sessions/{lecture}/close", json={"approve_mismatch": True})
    topic = lecturer.get(f"/api/courses/{COURSE}/next-class").json()["plan"][-1]
    new = lecturer.post("/api/sessions/start", json={"course_id": COURSE}).json()["session_id"]
    again = lecturer.post(f"/api/sessions/{new}/polls", json={**topic["question"], "is_concept": True, "plan_item_id": topic["id"]}).json()["poll_id"]
    vote(group, again, [1, 0, 0])
    assert lecturer.post(f"/api/polls/{again}/revote").status_code == 200
    vote(group[:2], again, [1, 1])
    lecturer.post(f"/api/polls/{again}/close")
    row = next(item for item in lecturer.get(f"/api/sessions/{new}/plan").json()["plan"] if item["id"] == topic["id"])
    assert row["now"]["first"] == {"correct": 1, "voters": 3} and "both" not in row["now"]
    assert row["last_time"]["first"] == {"correct": 1, "voters": 3}


def test_a_part_of_a_topic_that_was_covered_meanwhile_is_not_linked(lecturer, group, opened):
    """The lecturer ticked the topic before its question was asked, so a weak answer can be suggested again."""
    lecture, poll = opened
    vote(group, poll, [0, 0, 1])
    lecturer.post(f"/api/polls/{poll}/close")
    step(lecturer, poll, "decide", decision="next")
    lecturer.post(f"/api/sessions/{lecture}/close", json={"approve_mismatch": True})
    topic = lecturer.get(f"/api/courses/{COURSE}/next-class").json()["plan"][-1]
    question = {**topic["question"], "question": "Which end changes first?"}
    part = lecturer.post(f"/api/courses/{COURSE}/parts", json={"kind": "question", "title": question["question"], "options": question["options"],
                         "correct_option": question["correct_option"], "minutes": 5, "plan_item_id": topic["id"]}).json()["id"]
    new = lecturer.post("/api/sessions/start", json={"course_id": COURSE}).json()["session_id"]
    assert lecturer.patch(f"/api/plan/{topic['id']}", json={"done": True}).status_code == 200
    lecturer.post(f"/api/parts/{part}/start")
    asked = screen(lecturer, new)["polls"][0]
    assert asked["plan_item_id"] is None
    vote(group, asked["poll_id"], [0, 0, 0])
    lecturer.post(f"/api/sessions/{new}/close", json={"approve_mismatch": True})
    found = lecturer.get(f"/api/courses/{COURSE}/next-class").json()["suggestions"]
    assert "Which end changes first?" in [item["label"] for item in found]


def test_another_question_is_not_compared_with_the_last_one(lecturer, group, opened):
    lecture, poll = opened
    vote(group, poll, [0, 0, 1])
    lecturer.post(f"/api/polls/{poll}/close")
    step(lecturer, poll, "decide", decision="next")
    lecturer.post(f"/api/sessions/{lecture}/close", json={"approve_mismatch": True})
    topic = lecturer.get(f"/api/courses/{COURSE}/next-class").json()["plan"][-1]
    new = lecturer.post("/api/sessions/start", json={"course_id": COURSE}).json()["session_id"]
    other = lecturer.post(f"/api/sessions/{new}/polls", json={**QUESTION, "question": "Something new?", "is_concept": True,
                                                             "plan_item_id": topic["id"]}).json()["poll_id"]
    vote(group, other, [1, 1, 1])
    lecturer.post(f"/api/polls/{other}/close")
    row = next(item for item in lecturer.get(f"/api/sessions/{new}/plan").json()["plan"] if item["id"] == topic["id"])
    assert row["now"]["correct"] == 3 and row["last_time"] is None
