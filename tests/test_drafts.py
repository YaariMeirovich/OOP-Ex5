"""Preparing a lecture before class: only its lecturer sees it, and starting it makes the lecture of the class."""
import pytest
from conftest import COURSE

from backend.classroom import media
from backend.core import config, models

DECK = config.EXAMPLES / "demo.pdf"
HERE = f"/api/courses/{COURSE}"
POLL = {"question": "Which item leaves first?", "options": ["The last one", "The first one"]}
CONCEPT = {**POLL, "question": "What is on top?", "is_concept": True, "correct_option": 1}


@pytest.fixture
def draft(lecturer):
    """The path of a lecture in preparation with slides and two polls."""
    path = f"/api/drafts/{lecturer.post(f'{HERE}/drafts', json={'title': 'Stacks'}).json()['id']}"
    sent = lecturer.post(f"{path}/slides", files={"file": ("d.pdf", DECK.read_bytes(), "application/pdf")})
    assert sent.status_code == 200, sent.text
    for poll in (POLL, CONCEPT):
        assert lecturer.post(f"{path}/polls", json=poll).status_code == 200
    return path


def notifications(client):
    answer = client.get("/api/notifications").json()
    return [row["kind"] for row in (answer["items"] if isinstance(answer, dict) else answer)]


def test_nobody_but_the_lecturer_sees_a_lecture_in_preparation(draft, lecturer, student, db):
    [row] = lecturer.get(f"{HERE}/drafts").json()
    assert row == {"id": 1, "title": "Stacks", "slide_count": 3, "poll_count": 2}
    assert lecturer.get(f"{draft}/slides/1").headers["content-type"] == "image/png"
    assert student.get(f"{HERE}/drafts").status_code == student.get(draft).status_code == student.get(f"{draft}/slides/1").status_code == 403
    # It is not a lecture yet, so it is in no list, number, practice or message.
    assert student.get(f"{HERE}/sessions").json() == lecturer.get(f"{HERE}/sessions").json() == []
    assert student.get(f"{HERE}/overview").json()["sessions_count"] == 0 and student.get(f"{HERE}/practice").json()["sources"] == []
    assert notifications(student) == [] and db.query(models.Session).count() == 0


def test_starting_opens_the_lecture_with_everything_ready(draft, lecturer, student):
    lecture = lecturer.post(f"{draft}/start").json()["session_id"]
    status = student.get(f"/api/sessions/{lecture}/status").json()
    assert (status["title"], status["slide_count"], status["slide"], status["is_active"], status["attendance_open"]) == ("Stacks", 3, 1, True, True)
    assert student.get(f"/api/sessions/{lecture}/slides/1").status_code == 200
    assert student.get(f"/api/sessions/{lecture}/slides/2").status_code == 403  # not shown yet
    assert notifications(student) == ["new_session"]
    # It is a lecture now, and the preparation is closed.
    assert lecturer.get(f"{HERE}/drafts").json() == [] and lecturer.get(draft).status_code == 409
    assert lecturer.post(f"{draft}/start").status_code == 409
    assert not media.folder(media.DraftSlides(1)).exists()


def test_a_prepared_poll_waits_until_the_lecturer_opens_it(draft, lecturer, student):
    [first, concept] = lecturer.get(draft).json()["polls"]
    assert lecturer.post(f"/api/draft-polls/{first['id']}/open").status_code == 409  # no class yet
    lecture = lecturer.post(f"{draft}/start").json()["session_id"]
    here = f"/api/sessions/{lecture}"
    assert student.get(f"{here}/polls").json() == [] and student.get(f"{here}/prepared-polls").status_code == 403
    assert [poll["question"] for poll in lecturer.get(f"{here}/prepared-polls").json()] == [POLL["question"], CONCEPT["question"]]
    opened = lecturer.post(f"/api/draft-polls/{first['id']}/open").json()["poll_id"]
    [poll] = student.get(f"{here}/polls").json()
    assert (poll["poll_id"], poll["question"], poll["options"], poll["is_active"], poll["slide"]) == (opened, *POLL.values(), True, 1)
    assert student.post(f"/api/polls/{opened}/vote", json={"option": 0}).status_code == 200
    assert lecturer.post(f"/api/draft-polls/{first['id']}/open").status_code == 404  # a second press
    assert lecturer.post(f"/api/draft-polls/{concept['id']}/open").status_code == 409  # one vote at a time
    assert len(lecturer.get(f"{here}/prepared-polls").json()) == 1  # and it still waits
    lecturer.post(f"/api/polls/{opened}/close")
    assert lecturer.post(f"/api/draft-polls/{concept['id']}/open").status_code == 200
    seen = student.get(f"{here}/polls").json()[0]
    assert seen["is_concept"] and seen["correct_option"] is None  # the answer stays hidden, as in every concept question


def test_a_poll_that_was_not_used_is_not_opened_after_class(draft, lecturer):
    poll = lecturer.get(draft).json()["polls"][0]["id"]
    lecture = lecturer.post(f"{draft}/start").json()["session_id"]
    lecturer.post(f"/api/sessions/{lecture}/close", json={"approve_mismatch": True})
    assert lecturer.post(f"/api/draft-polls/{poll}/open").status_code == 409


def test_only_one_lecture_is_live(draft, lecturer, lecture):
    refused = lecturer.post(f"{draft}/start")
    assert refused.status_code == 409 and refused.json()["detail"]["code"] == "LIVE"
    lecturer.post(f"/api/sessions/{lecture}/close", json={"approve_mismatch": True})
    assert lecturer.post(f"{draft}/start").status_code == 200


def test_everything_can_change_before_class(draft, lecturer):
    assert lecturer.patch(draft, json={"title": " Queues "}).json() == {"title": "Queues"}
    first, second = (poll["id"] for poll in lecturer.get(draft).json()["polls"])
    assert lecturer.put(f"/api/draft-polls/{first}", json={**POLL, "question": "New", "allow_multiple": True}).json()["allow_multiple"]
    assert lecturer.delete(f"/api/draft-polls/{second}").status_code == 200
    before = lecturer.get(draft).json()
    assert before["title"] == "Queues" and [poll["question"] for poll in before["polls"]] == ["New"]
    # A broken file changes nothing, and a good one takes the place of the slides.
    assert lecturer.post(f"{draft}/slides", files={"file": ("d.pdf", b"broken", "application/pdf")}).status_code == 422
    assert lecturer.get(draft).json() == before
    assert lecturer.post(f"{draft}/slides", files={"file": ("d.pdf", DECK.read_bytes(), "application/pdf")}).json()["slides_rev"] != before["slides_rev"]


@pytest.mark.parametrize("wrong", [{"options": ["a", "a"]}, {"options": ["a"]}, {"correct_option": 0},
                                   {"is_concept": True, "allow_multiple": True}, {"is_concept": True, "correct_option": 2}])
def test_a_poll_that_makes_no_sense_is_refused(draft, lecturer, wrong):
    assert lecturer.post(f"{draft}/polls", json={**POLL, **wrong}).status_code in (400, 422)


def test_nothing_stays_after_deleting(draft, lecturer, db):
    folder = media.folder(media.DraftSlides(1))
    assert folder.exists() and lecturer.delete(draft).status_code == 200
    assert not folder.exists() and lecturer.get(draft).status_code == 404 and db.query(models.DraftPoll).count() == 0


@pytest.mark.parametrize("started", [False, True])
def test_a_deleted_course_or_lecture_takes_its_preparation(draft, lecturer, db, started):
    if started:
        lecture = lecturer.post(f"{draft}/start").json()["session_id"]
        lecturer.post(f"/api/sessions/{lecture}/close", json={"approve_mismatch": True})
        assert lecturer.delete(f"/api/sessions/{lecture}").status_code == 200
    else:
        assert lecturer.delete(HERE).status_code == 200
        assert not media.folder(media.DraftSlides(1)).exists()
    assert db.query(models.LectureDraft).count() == db.query(models.DraftPoll).count() == 0


def test_a_lecture_without_slides_or_a_name_can_start(lecturer):
    draft = lecturer.post(f"{HERE}/drafts", json={}).json()["id"]
    lecture = lecturer.post(f"/api/drafts/{draft}/start").json()["session_id"]
    status = lecturer.get(f"/api/sessions/{lecture}/status").json()
    assert status["title"] is None and status["slide_count"] == 0 and status["number"] == 1
