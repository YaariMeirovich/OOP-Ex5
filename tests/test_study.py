"""Private notes, the course notebook, and practice with approved concept questions."""
from concurrent.futures import ThreadPoolExecutor

import pytest
from conftest import COURSE, LECTURER, STUDENT, STUDENT2

import main
from backend.core import config, models
from backend.learning import study

SECRET = "my private thought 7391"
DECK = (config.EXAMPLES / "demo.pdf").read_bytes()


def write(client, lecture, text="", slide=1, version=0, bookmark=False):
    return client.put(f"/api/sessions/{lecture}/notes/{slide}",
                      json={"text": text, "bookmark": bookmark, "version": version})


@pytest.fixture
def slides(lecturer, lecture):
    sent = lecturer.post(f"/api/sessions/{lecture}/slides", files={"file": ("d.pdf", DECK, "application/pdf")})
    assert sent.status_code == 200
    return lecture


def concept(lecturer, lecture, close=True, correct=1, practice=True):
    poll = lecturer.post(f"/api/sessions/{lecture}/polls", json={
        "question": "Which one?", "options": ["red", "green", "blue"], "is_concept": True,
        "correct_option": correct}).json()["poll_id"]
    if close:
        assert lecturer.post(f"/api/polls/{poll}/close").status_code == 200
    if close and practice:
        assert lecturer.patch(f"/api/polls/{poll}/practice", json={
            "in_practice": True, "explanation": "BECAUSE-GREEN"}).status_code == 200
    return poll


def cards(client):
    return client.get(f"/api/courses/{COURSE}/practice")


# ---- Notes ----
def test_note_is_saved_changed_and_deleted_when_empty(student, slides):
    first = write(student, slides, "one", slide=2).json()
    assert first["version"] > 0 and first["updated_at"].endswith("Z")
    second = write(student, slides, "two", slide=2, version=first["version"], bookmark=True).json()
    assert second["version"] == first["version"] + 1
    assert student.get(f"/api/sessions/{slides}/notes").json() == [second]
    # An empty text with a bookmark stays; without one the note is gone.
    only_mark = write(student, slides, " ", slide=2, version=second["version"], bookmark=True).json()
    assert student.get(f"/api/sessions/{slides}/notes").json()[0]["bookmark"] is True
    assert write(student, slides, "", slide=2, version=only_mark["version"]).json()["version"] == 0
    assert student.get(f"/api/sessions/{slides}/notes").json() == []


def test_second_tab_never_overwrites_the_first(student, lecture):
    start = write(student, lecture, "start", slide=0).json()["version"]
    assert write(student, lecture, "tab A", slide=0, version=start).status_code == 200
    refused = write(student, lecture, "tab B", slide=0, version=start)
    assert refused.status_code == 409
    assert refused.json()["detail"]["code"] == "NOTE_CHANGED"
    assert refused.json()["detail"]["note"]["text"] == "tab A"
    # Two new notes on the same slide, and a note that was deleted meanwhile
    assert write(student, lecture, "tab B", slide=0, version=0).status_code == 409
    write(student, lecture, "", slide=0, version=start + 1)
    gone = write(student, lecture, "tab B", slide=0, version=start + 1)
    assert gone.status_code == 409 and gone.json()["detail"]["note"] is None


def test_deleted_and_rewritten_note_does_not_reuse_an_old_version(student, lecture, monkeypatch):
    old = write(student, lecture, "old", slide=0).json()["version"]
    write(student, lecture, "", slide=0, version=old)
    monkeypatch.setattr(study.time, "time_ns", lambda: (old + 5) * 1_000_000)
    assert write(student, lecture, "new", slide=0).json()["version"] != old
    assert write(student, lecture, "stale tab", slide=0, version=old).status_code == 409


def test_repeated_save_after_a_lost_answer_succeeds(student, lecture):
    saved = write(student, lecture, "same", slide=0).json()
    assert write(student, lecture, "same", slide=0, version=0).json() == saved
    assert write(student, lecture, "", slide=1 - 1, version=saved["version"]).status_code == 200
    assert write(student, lecture, "", slide=0, version=saved["version"]).status_code == 200


def test_parallel_first_saves_make_one_note(student, lecture, db):
    with ThreadPoolExecutor(6) as pool:
        codes = sorted(r.status_code for r in pool.map(lambda n: write(student, lecture, f"text {n}", slide=0), range(6)))
    assert codes == [200] + [409] * 5
    assert db.query(models.Note).count() == 1


def test_note_limits(student, slides, lecturer):
    count = lecturer.get(f"/api/sessions/{slides}/status").json()["slide_count"]
    assert write(student, slides, "x", slide=count).status_code == 200
    assert write(student, slides, "x", slide=count + 1).status_code == 400
    assert write(student, slides, "x", slide=-1).status_code == 400
    assert write(student, slides, "x" * 4000, slide=0).status_code == 200
    assert write(student, slides, "x" * 4001, slide=2).status_code == 422
    assert write(student, 9999, "x").status_code == 404


def test_the_notebook_file_in_hebrew(student, slides):
    write(student, slides, "own words", slide=1, bookmark=True)
    write(student, slides, "all of it", slide=0)
    file = student.get(f"/api/courses/{COURSE}/notebook.md?language=he").text
    assert "### שקופית 1 (עם סימנייה)" in file and "### כל ההרצאה" in file and "> own words" in file
    assert "Slide" not in file and "Whole lecture" not in file


def test_notes_are_invisible_to_everybody_else(app, student, student2, lecturer, outsider, other_lecturer, slides):
    write(student, slides, SECRET, slide=1, bookmark=True)
    own = [f"/api/sessions/{slides}/notes", f"/api/courses/{COURSE}/notebook", f"/api/courses/{COURSE}/notebook.md"]
    for path in own:
        assert SECRET in student.get(path).text
        assert student2.get(path).status_code == 200 and SECRET not in student2.get(path).text
        for client in (lecturer, outsider, other_lecturer):
            assert client.get(path).status_code == 403
    for client in (lecturer, outsider, other_lecturer):
        assert write(client, slides, "x").status_code == 403
    # A classmate's save on the same slide is a separate note.
    assert write(student2, slides, "mine", slide=1).status_code == 200
    assert student.get(own[0]).json()[0]["text"] == SECRET
    # Every GET route of the application, as the lecturer and as a classmate
    for client in (lecturer, student2):
        for path, item in main.app.openapi()["paths"].items():
            if "get" in item:
                url = (path.replace("{course_id}", COURSE).replace("{session_id}", str(slides))
                       .replace("{number}", "1").replace("{email}", STUDENT))
                assert SECRET not in client.get(url.split("{")[0] + "1" if "{" in url else url).text, path
    with lecturer.websocket_connect(f"/ws/sessions/{slides}") as socket:
        assert SECRET not in str([socket.receive_json(), socket.receive_json()])


def test_removed_student_loses_access_but_the_notes_come_back(student, lecturer, lecture):
    write(student, lecture, SECRET, slide=0)
    lecturer.delete(f"/api/courses/{COURSE}/students/{STUDENT}")
    for path in (f"/api/sessions/{lecture}/notes", f"/api/courses/{COURSE}/notebook",
                 f"/api/courses/{COURSE}/notebook.md", f"/api/courses/{COURSE}/practice"):
        assert student.get(path).status_code == 403
    assert write(student, lecture, "x", slide=0).status_code == 403
    lecturer.post(f"/api/courses/{COURSE}/students", json={"email": STUDENT})
    assert student.get(f"/api/sessions/{lecture}/notes").json()[0]["text"] == SECRET


def test_deleting_the_lecture_deletes_its_notes(student, lecturer, lecture, db):
    write(student, lecture, "x", slide=0)
    concept(lecturer, lecture)
    student.post("/api/practice/1/answer", json={"option": 0})
    lecturer.post(f"/api/sessions/{lecture}/close", json={"approve_mismatch": True})
    assert lecturer.delete(f"/api/sessions/{lecture}").status_code == 200
    assert db.query(models.Note).count() == db.query(models.PracticeAttempt).count() == 0


# ---- Notebook ----
def test_notebook_search_is_literal_and_filters_bookmarks(student, lecturer, slides):
    lecturer.patch(f"/api/sessions/{slides}", json={"title": "Big O"})
    write(student, slides, "100% sure", slide=1, bookmark=True)
    write(student, slides, "100 points, a_b", slide=2)
    write(student, slides, "aXb and מחסנית \\ end", slide=3)

    def found(**query):
        return [n["slide"] for n in student.get(f"/api/courses/{COURSE}/notebook", params=query).json()]
    assert found() == [1, 2, 3]
    assert found(q="100%") == [1]
    assert found(q="a_b") == [2]
    assert found(q="AXB") == [3]
    assert found(q="מחסנית") == [3]
    assert found(q="\\") == [3]
    assert found(q="big o") == [1, 2, 3]
    assert found(q="'; DROP TABLE notes; --") == []
    assert found(bookmarks=True) == [1]
    assert found(q="100", bookmarks=True) == [1]
    first = student.get(f"/api/courses/{COURSE}/notebook").json()[0]
    assert first == {"session_id": slides, "lecture_title": "Big O", "slide": 1, "text": "100% sure",
                     "bookmark": True}


def test_markdown_export_is_safe(student, lecturer, slides):
    lecturer.patch(f"/api/sessions/{slides}", json={"title": "![x](http://evil.test/a.png) <img src=x>"})
    write(student, slides, "# not a heading\n<script>alert(1)</script>\n\nשלום", slide=2, bookmark=True)
    write(student, slides, "general", slide=0)
    answer = student.get(f"/api/courses/{COURSE}/notebook.md")
    assert answer.headers["content-type"] == "text/markdown; charset=utf-8"
    assert answer.headers["content-disposition"] == f'attachment; filename="notebook-{COURSE}.md"'
    assert answer.headers["cache-control"] == "no-store"
    lines = answer.text.split("\n")
    assert "<script" not in answer.text and "<img" not in answer.text and "](http" not in answer.text
    assert "> # not a heading" in lines and "> &lt;script>alert(1)&lt;/script>" in lines and "> שלום" in lines
    assert lines.index("### Whole lecture") < lines.index("### Slide 2 (bookmarked)")


# ---- Practice ----
def test_practice_needs_a_closed_approved_concept_question(student, lecturer, lecture):
    poll = concept(lecturer, lecture, close=False)
    settings = f"/api/polls/{poll}/practice"
    refused = lecturer.patch(settings, json={"in_practice": True})
    assert refused.status_code == 409 and refused.json()["detail"]["code"] == "POLL_OPEN"
    for action in ("answer", "reveal"):
        early = student.post(f"/api/practice/{poll}/{action}", json={"option": 1})
        assert early.status_code == 409 and early.json()["detail"]["code"] == "POLL_OPEN"
        assert "correct" not in early.text
    lecturer.post(f"/api/polls/{poll}/close")
    assert cards(student).json() == []
    assert student.post(f"/api/practice/{poll}/answer", json={"option": 1}).json()["detail"]["code"] == "NOT_PRACTICE"
    assert lecturer.patch(settings, json={"in_practice": True}).status_code == 200
    assert [card["poll_id"] for card in cards(student).json()] == [poll]
    lecturer.patch(settings, json={"in_practice": False})
    assert cards(student).json() == []
    assert student.post(f"/api/practice/{poll}/answer", json={"option": 1}).status_code == 409


def test_practice_settings_are_checked(student, lecturer, lecture):
    poll = concept(lecturer, lecture, correct=None, practice=False)
    settings = f"/api/polls/{poll}/practice"
    assert lecturer.patch(settings, json={"in_practice": True}).status_code == 400  # no correct answer yet
    assert lecturer.patch(settings, json={"in_practice": True, "correct_option": 3}).status_code == 400
    assert lecturer.patch(settings, json={"in_practice": True, "explanation": "x" * 1001}).status_code == 422
    assert student.patch(settings, json={"in_practice": True, "correct_option": 0}).status_code == 403
    assert lecturer.patch(settings, json={"in_practice": True, "correct_option": 0, "explanation": " why "}).json() \
        == {"in_practice": True, "correct_option": 0, "explanation": "why"}
    assert lecturer.patch(settings, json={"in_practice": True}).json()["explanation"] == "why"  # left out = kept
    plain = lecturer.post(f"/api/sessions/{lecture}/polls", json={"question": "Q", "options": ["a", "b"]}).json()
    lecturer.post(f"/api/polls/{plain['poll_id']}/close")
    assert lecturer.patch(f"/api/polls/{plain['poll_id']}/practice", json={"in_practice": True}).status_code == 400


def test_answer_leaves_the_server_only_when_solved_or_asked_for(student, student2, lecturer, lecture):
    poll = concept(lecturer, lecture)
    path = f"/api/practice/{poll}"
    untouched = cards(student)
    assert "BECAUSE" not in untouched.text
    assert untouched.json()[0]["correct_option"] is None and untouched.json()[0]["tries"] == 0
    early = student.post(f"{path}/reveal")
    assert early.status_code == 409 and early.json()["detail"]["code"] == "TRY_FIRST" and "BECAUSE" not in early.text

    wrong = student.post(f"{path}/answer", json={"option": 0})
    assert wrong.json() == {"correct": False, "slide": None, "session_id": lecture, "solved": False, "tries": 1,
                            "last_option": 0, "correct_option": None, "explanation": None}
    assert "BECAUSE" not in cards(student).text
    assert "BECAUSE" not in student.get(f"/api/sessions/{lecture}/polls").text
    shown = student.post(f"{path}/reveal").json()
    assert (shown["correct_option"], shown["explanation"], shown["solved"]) == (1, "BECAUSE-GREEN", False)
    assert "BECAUSE" in cards(student).text
    assert "BECAUSE" not in cards(student2).text  # my progress is not my classmate's

    right = student.post(f"{path}/answer", json={"option": 1}).json()
    assert right["correct"] and right["solved"] and right["tries"] == 2
    again = student.post(f"{path}/answer", json={"option": 2}).json()
    assert again["solved"] and again["tries"] == 2 and again["last_option"] == 1
    for option in (-1, 3):
        assert student2.post(f"{path}/answer", json={"option": option}).status_code == 400
    assert student2.post(f"{path}/answer", json={"option": True}).status_code == 422


def test_double_tap_is_one_attempt(student, lecturer, lecture, db):
    poll = concept(lecturer, lecture)
    with ThreadPoolExecutor(6) as pool:
        codes = {r.status_code for r in pool.map(
            lambda _: student.post(f"/api/practice/{poll}/answer", json={"option": 1}), range(6))}
    assert codes == {200}
    attempt = db.query(models.PracticeAttempt).one()
    assert attempt.tries == 1 and attempt.solved


def test_only_students_of_the_course_practise(lecturer, outsider, other_lecturer, lecture):
    poll = concept(lecturer, lecture)
    for client in (lecturer, outsider, other_lecturer):
        assert client.post(f"/api/practice/{poll}/answer", json={"option": 1}).status_code == 403
        assert client.post(f"/api/practice/{poll}/reveal").status_code == 403
    for client in (outsider, other_lecturer):
        assert cards(client).status_code == 403
        assert client.patch(f"/api/polls/{poll}/practice", json={"in_practice": False}).status_code == 403


def test_changed_answer_judges_earlier_tries_again(student, student2, lecturer, lecture):
    poll = concept(lecturer, lecture)
    student.post(f"/api/practice/{poll}/answer", json={"option": 1})
    student2.post(f"/api/practice/{poll}/answer", json={"option": 2})
    lecturer.patch(f"/api/polls/{poll}/practice", json={"in_practice": True, "correct_option": 2})
    assert cards(student).json()[0]["solved"] is False and cards(student).json()[0]["correct_option"] is None
    assert cards(student2).json()[0]["solved"] is True


def test_lecturer_sees_totals_only_from_three_students(student, student2, lecturer, lecture, db):
    poll = concept(lecturer, lecture)
    student.post(f"/api/practice/{poll}/answer", json={"option": 0})
    student.post(f"/api/practice/{poll}/answer", json={"option": 1})
    student2.post(f"/api/practice/{poll}/answer", json={"option": 1})
    card = cards(lecturer).json()[0]
    assert card["students"] is card["first_correct"] is None and card["few"] is True
    db.add(models.PracticeAttempt(poll_id=poll, student_email="third@example.com", first_option=1, last_option=1,
                                  solved=True))
    db.commit()
    answer = cards(lecturer)
    assert (answer.json()[0]["students"], answer.json()[0]["first_correct"]) == (3, 2)  # the first try counts
    assert "few" not in answer.json()[0]
    assert not any(name in answer.text for name in (STUDENT, STUDENT2, "third@", LECTURER, "Student"))
    # Removing a student does not change the numbers, so a removal reveals nothing.
    lecturer.delete(f"/api/courses/{COURSE}/students/{STUDENT}")
    assert cards(lecturer).json()[0]["students"] == 3
