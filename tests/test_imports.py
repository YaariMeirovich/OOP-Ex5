"""Submissions from a table of the lecturer. GitHub is always replaced: no test asks it."""
import io
import json
import threading
import zipfile
from concurrent.futures import ThreadPoolExecutor

import httpx
import openpyxl
import pytest

from backend.core import models
from backend.homework import import_table, imports, same_work, views
from backend.homework.assessment import Assessment
from backend.services import ai, github as github_service, uploads
from backend.services.github import Repository
from conftest import COURSE, STUDENT, STUDENT2
from test_assignments import create, gemini  # noqa: F401  (gemini is a fixture)

NOA, OMER = STUDENT, STUDENT2


def repository(**files):
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        for name, text in (files or {"main.py": "class Stack:\n    pass\n"}).items():
            archive.writestr(f"project-abc123/{name}", text)
    return output.getvalue()


@pytest.fixture
def github(monkeypatch):
    """github.sites is path -> content. Every address that was asked is in github.asked."""
    class GitHub:
        sites, asked = {}, []
    GitHub.sites, GitHub.asked = {"noa/stack": repository(), "omer/stack": repository(**{"main.py": "x = 1\n"})}, []

    def handle(self, request):
        GitHub.asked.append(str(request.url))
        assert request.url.host == "codeload.github.com" and request.url.scheme == "https"
        owner, name, _, *reference = request.url.path.strip("/").split("/")
        found = GitHub.sites.get(f"{owner}/{name}@{'/'.join(reference)}" if reference != ["HEAD"] else f"{owner}/{name}")
        if isinstance(found, (int, Exception)):
            if isinstance(found, Exception):
                raise found
            return httpx.Response(found)
        return httpx.Response(200, content=found) if found else httpx.Response(404)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", handle)
    imports.ImportJob.newest.clear()
    yield GitHub
    imports.ImportJob.newest.clear()


@pytest.fixture
def now(monkeypatch):
    """The work of the background is done before the request ends."""
    monkeypatch.setattr(ai, "background", lambda function, *args: function(*args))


@pytest.fixture
def homework(lecturer):
    return create(lecturer).json()["assignment_id"]


def excel(rows, links=()):
    book = openpyxl.Workbook()
    for row in rows:
        book.active.append(row)
    for cell, address in links:
        book.active[cell].hyperlink = address
    output = io.BytesIO()
    book.save(output)
    return output.getvalue()


def send(client, homework, content, name="class.xlsx"):
    return client.post(f"/api/assignments/{homework}/import", files={"file": (name, content)})


def rows(client, homework):
    return client.get(f"/api/assignments/{homework}/import").json()["rows"]


def is_import(job):
    """A job of the background: a bound method of ImportJob, or a function of something else."""
    return getattr(job, "__func__", None) is imports.ImportJob.run


def submissions(client, homework):
    return {row["student_email"]: row for row in client.get(f"/api/assignments/{homework}/submissions").json()}


def test_a_table_becomes_submissions(lecturer, student, homework, github, now, db):
    table = excel([["Student", "Email", "Repository"], ["Noa", NOA, "https://github.com/noa/stack"], ["Omer", OMER, "github.com/omer/stack.git"]])
    answer = send(lecturer, homework, table)
    assert answer.status_code == 200, answer.text
    assert [(row["line"], row["link"], row["state"]) for row in rows(lecturer, homework)] == [(2, "noa/stack", "saved"), (3, "omer/stack", "saved")]
    work = submissions(lecturer, homework)
    assert set(work) == {NOA, OMER} and work[NOA]["file_url"] == "github.com/noa/stack" and work[NOA]["imported"]
    assert "class Stack" in db.query(models.Submission).filter_by(student_email=NOA).one().extracted_text
    file = student.get(f"/api/submissions/{work[NOA]['id']}/file")
    assert zipfile.ZipFile(io.BytesIO(file.content)).namelist() == ["project-abc123/main.py"]
    assert db.query(models.Notification).filter_by(kind="submission_added").count() == 2


@pytest.mark.parametrize("line", [
    ["https://github.com/noa/stack", NOA], [NOA.upper(), "see https://www.github.com/noa/stack/ please"], ["Noa Student", "git@github.com:noa/stack.git"],
    ["  noa   STUDENT ", "http://github.com/noa/stack"], ["Student", "Noa", "", "https://github.com/noa/stack#readme"], [1, None, "Noa", "Student", "https://github.com/noa/stack?tab=x"],
    ["somebody@gmail.com", "Noa Student", "https://github.com/noa/stack"], [NOA, '=HYPERLINK("https://github.com/noa/stack","My work")']])
def test_no_fixed_form(lecturer, homework, github, now, db, line):
    """The student and the link are found in any column, by email or by name."""
    db.query(models.User).filter_by(email=NOA).update({"name": "Noa Student"})
    db.commit()
    assert send(lecturer, homework, excel([line])).status_code == 200
    assert [(row["link"], row["state"]) for row in rows(lecturer, homework)] == [("noa/stack", "saved")]
    assert list(submissions(lecturer, homework)) == [NOA]


def test_a_link_behind_the_words_of_a_cell(lecturer, homework, github, now):
    send(lecturer, homework, excel([[NOA, "My project"]], [("B1", "https://github.com/noa/stack")]))
    assert rows(lecturer, homework)[0]["state"] == "saved"


@pytest.mark.parametrize("text", [f"email,link\n{NOA},https://github.com/noa/stack\n", f"אימייל;קישור\r\n{NOA};https://github.com/noa/stack\r\n",
                                  f"{NOA}\thttps://github.com/noa/stack"])
def test_csv(lecturer, homework, github, now, text):
    assert send(lecturer, homework, text.encode("utf-8-sig"), "class.CSV").status_code == 200
    assert [row["state"] for row in rows(lecturer, homework)] == ["saved"]


def test_students_who_worked_together(lecturer, student, student2, homework, github, now):
    """One line with two students. Each one has a file of their own, so one who hands in again does not remove the file of the other."""
    send(lecturer, homework, excel([[NOA, OMER, "https://github.com/noa/stack"]]))
    work = submissions(lecturer, homework)
    assert set(work) == {NOA, OMER}
    assert student.post(f"/api/assignments/{homework}/submissions", files={"files": ("a.py", b"x")}).status_code == 200
    assert student2.get(f"/api/submissions/{work[OMER]['id']}/file").status_code == 200


def test_every_problem_is_said_in_its_line(lecturer, homework, github, now):
    github.sites["big/one"], github.sites["busy/one"], github.sites["odd/one"] = b"x" * 10, 503, b"<html>"
    table = excel([["Ex 1", "", ""], [NOA, "https://github.com/noa/gone"], ["stranger@example.com", "https://github.com/x/y"], [OMER, "https://gitlab.com/omer/stack"],
                   [OMER, "https://github.com/busy/one"], [OMER, "https://github.com/omer/stack"]])
    send(lecturer, homework, table)
    said = {row["line"]: (row["state"], row["message"]) for row in rows(lecturer, homework)}
    assert said == {
        2: ("failed", "The repository was not found. It may be private, or the link is wrong"),
        3: ("failed", "No student of this course was found in this line"),
        4: ("failed", "No link to a GitHub repository"),
        5: ("failed", "GitHub did not answer. Import the file again in a few minutes"),
        6: ("failed", "This student already has an earlier line in the file")}
    assert submissions(lecturer, homework) == {}
    for bad in ("odd/one", "big/one"):
        send(lecturer, homework, excel([[NOA, f"https://github.com/{bad}"]]))
        assert rows(lecturer, homework)[0]["state"] == "failed"


def test_a_name_of_two_students_finds_nobody(lecturer, homework, github, now, db):
    db.query(models.User).filter(models.User.email.in_([NOA, OMER])).update({"name": "Noa Cohen"})
    db.commit()
    send(lecturer, homework, excel([["Noa Cohen", "https://github.com/noa/stack"]]))
    assert rows(lecturer, homework)[0]["message"] == "Noa Cohen may be somebody else in this line. Write the email too"


def test_an_empty_cell_is_not_a_student_without_a_name():
    """One student of the course had no name yet, and got the work of everybody whose line had an empty cell."""
    people = {NOA: "Noa Cohen", OMER: ""}
    assert import_table.students_in(["Noa Cohen", "", "https://github.com/noa/stack"], people) == ([NOA], "")
    assert import_table.students_in(["Somebody else", "", "https://github.com/x/stack"], people) == ([], "")


def test_the_branch_of_the_link(lecturer, homework, github, now, db):
    github.sites["noa/stack@refs/heads/dev"] = repository(**{"dev.py": "branch = 1"})
    send(lecturer, homework, excel([[NOA, "https://github.com/noa/stack/tree/dev/ex5"]]))  # a folder inside the branch
    assert "branch = 1" in db.query(models.Submission).one().extracted_text


def test_only_github_is_asked(lecturer, homework, github, now):
    """The address is built from the name of the repository, so a table cannot send the server to another place."""
    evil = ["https://evil.example/github.com/../x", "https://github.com.evil.example/a/b", "https://notgithub.com/a/b", "http://169.254.169.254/latest", "https://github.com/../..",
            "https://github.com/a/..", "https://github.com/a/b/tree/../../x", "file:///etc/passwd"]
    send(lecturer, homework, excel([[f"{NOA}", link] for link in evil]))
    assert all(address.startswith("https://codeload.github.com/") and ".." not in address for address in github.asked)
    assert submissions(lecturer, homework) == {}


def test_a_repository_that_is_too_large(lecturer, homework, github, now, monkeypatch):
    monkeypatch.setattr(github_service, "MAX_REPOSITORY", 50)
    send(lecturer, homework, excel([[NOA, "https://github.com/noa/stack"]]))
    assert rows(lecturer, homework)[0]["message"] == "The repository is larger than 50 MB"


# ---- the lecturer and the student both brought work

LINE = [[NOA, "https://github.com/noa/stack"]]
MAIN = b"class Stack:\n    pass\n"  # what is in the repository


def hand_in(client, homework, *files):
    return client.post(f"/api/assignments/{homework}/submissions", files=[("files", file) for file in files])


def by_hand(**files):
    """A ZIP that the student made: another folder, and what Git, Python and the Mac leave behind."""
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, text in {"my work/.git/HEAD": "ref", "my work/__pycache__/main.pyc": "x", "my work/.DS_Store": "x", "my work/empty/__init__.py": "", **files}.items():
            archive.writestr(name, text)
    return output.getvalue()


SAME = [("main.py", MAIN), ("other_name.py", MAIN.replace(b"\n", b"\r\n")), ("work.zip", repository()), ("work.zip", by_hand(**{"my work/src/main.py": MAIN}))]
OTHER = [("main.py", b"class Queue: pass"), ("work.pdf", b"%PDF-1.4 another form of the work"), ("work.zip", by_hand(**{"main.py": MAIN, "more.py": "x = 1"})),
         ("broken.zip", b"PK not really"), ("work.zip", by_hand())]


def files_of(homework):
    return {path.name for kind in ("import", "submission") for path in uploads.ROOT.glob(f"{kind}-*")}


@pytest.mark.parametrize("file", SAME, ids=["file", "windows", "github-zip", "own-zip"])
@pytest.mark.parametrize("student_first", [True, False])
def test_the_same_work_changes_nothing(lecturer, student, homework, github, now, db, file, student_first):
    before = files_of(homework)
    steps = [lambda: hand_in(student, homework, file), lambda: send(lecturer, homework, excel(LINE))]
    for step in steps if student_first else reversed(steps):
        assert step().status_code == 200
    row = db.query(models.Submission).one()
    assert row.imported is not student_first  # whoever was first stays, with the real time
    assert row.aside is None and len(files_of(homework) - before) == 1
    assert rows(lecturer, homework)[0]["state"] == "saved" and rows(lecturer, homework)[0]["message"] == ""


@pytest.mark.parametrize("file", OTHER, ids=lambda file: file[0])
@pytest.mark.parametrize("student_first", [True, False])
def test_other_work_and_the_one_of_the_lecturer_counts(lecturer, student, homework, github, now, db, file, student_first):
    """The same result in both orders. The work of the student does not count, and it is not lost."""
    before = files_of(homework)
    steps = [lambda: hand_in(student, homework, file), lambda: send(lecturer, homework, excel(LINE))]
    for step in steps if student_first else reversed(steps):
        assert step().status_code == 200
    row = db.query(models.Submission).one()
    assert row.imported and row.filename == "github.com/noa/stack" and "class Stack" in row.extracted_text
    assert row.aside.filename == file[0] and uploads.path_of(row.aside.stored_path).read_bytes() == file[1]
    assert len(files_of(homework) - before) == 2


def mine(client, homework):
    return client.get(f"/api/assignments/{homework}/my-submission").json()


@pytest.mark.parametrize("file", [SAME[0], OTHER[0]], ids=["same", "other"])
def test_a_student_who_was_first_is_told_nothing(lecturer, student, homework, github, now, db, file):
    """Not after the import, not after handing in again, and not after a newer version of the repository."""
    hand_in(student, homework, file)
    send(lecturer, homework, excel(LINE))
    assert mine(student, homework)["lecturer_was_first"] is False
    assert hand_in(student, homework, OTHER[1]).json()["lecturer_was_first"] is False
    github.sites["noa/stack"] = repository(**{"main.py": "newer = 1"})
    send(lecturer, homework, excel(LINE))
    assert rows(lecturer, homework)[0]["message"] == "" and mine(student, homework)["lecturer_was_first"] is False
    assert db.query(models.Notification).filter_by(kind="submission_added").count() == 0
    assert db.query(models.Submission).one().imported and uploads.path_of(db.query(models.Submission.stored_path).scalar())


@pytest.mark.parametrize("file", [SAME[0], OTHER[0]], ids=["same", "other"])
def test_a_student_who_comes_after_the_lecturer_is_told(lecturer, student, homework, github, now, db, file):
    send(lecturer, homework, excel(LINE))
    assert db.query(models.Notification).filter_by(kind="submission_added", recipient_email=NOA).count() == 1
    assert mine(student, homework)["lecturer_was_first"] is True
    assert hand_in(student, homework, file).json()["lecturer_was_first"] is True
    github.sites["noa/stack"] = repository(**{"main.py": "newer = 1"})
    send(lecturer, homework, excel(LINE))
    assert mine(student, homework)["lecturer_was_first"] is True
    work = submissions(lecturer, homework)[NOA]
    assert lecturer.post(f"/api/submissions/{work['id']}/grade", json={"grade": 90, "approved": True, "version": work["version"]}).status_code == 200
    assert mine(student, homework)["lecturer_was_first"] is False  # the grade is out, so a new version counts again


@pytest.mark.parametrize("attempt", range(6))
def test_both_at_the_same_moment(lecturer, student, homework, github, now, db, attempt):
    together = threading.Barrier(2, timeout=20)

    def go(step):
        together.wait()
        return step().status_code
    with ThreadPoolExecutor(2) as pool:
        done = list(pool.map(go, [lambda: hand_in(student, homework, OTHER[0]), lambda: send(lecturer, homework, excel(LINE))]))
    row = db.query(models.Submission).one()
    assert done == [200, 200] and row.imported and row.aside.filename == "main.py"
    assert uploads.path_of(row.stored_path) and uploads.path_of(row.aside.stored_path)


def test_only_the_newest_work_is_kept_aside_and_it_goes_with_the_assignment(lecturer, student, homework, github, now, db):
    before = files_of(homework)
    send(lecturer, homework, excel(LINE))
    for text in (b"one = 1", b"two = 2", b"three = 3"):
        hand_in(student, homework, ("a.py", text))
    aside = db.query(models.SetAsideWork).one()
    assert uploads.path_of(aside.stored_path).read_bytes() == b"three = 3" and len(files_of(homework) - before) == 2
    assert lecturer.delete(f"/api/assignments/{homework}").status_code == 200
    assert files_of(homework) == before and db.query(models.SetAsideWork).count() == 0


def test_the_ai_reads_only_the_work_that_counts(lecturer, student, homework, github, gemini):  # noqa: F811
    hand_in(student, homework, OTHER[0])  # its review waits, and by the time it runs another work counts
    send(lecturer, homework, excel(LINE))
    function, args = next(job for job in gemini.jobs if is_import(job[0]))
    function(*args)
    hand_in(student, homework, OTHER[0])
    gemini.jobs = [job for job in gemini.jobs if not is_import(job[0])]
    gemini.run()
    assert len(gemini.prompts) == 2 and all("class Stack" in prompt[0]["text"] for prompt in gemini.prompts)  # two reviews of one work


def test_after_the_grade_the_student_may_hand_in_a_new_version(lecturer, student, homework, github, now, db):
    """The lecturer brought the first version, and asked for a revision. The answer to it is from the student."""
    send(lecturer, homework, excel(LINE))
    work = submissions(lecturer, homework)[NOA]
    asked = {"grade": 70, "approved": True, "version": work["version"], "revision": {"items": ["Add tests"]}}
    assert lecturer.post(f"/api/submissions/{work['id']}/grade", json=asked).status_code == 200
    assert hand_in(student, homework, ("better.py", b"better = 1")).status_code == 200
    row = db.query(models.Submission).one()
    assert row.filename == "better.py" and row.aside is None and len(row.history) == 1
    send(lecturer, homework, excel(LINE))  # and an old table does not bring the first version back
    assert db.query(models.Submission.filename).scalar() == "better.py"


def test_a_work_that_unpacks_to_too_much_is_not_compared(lecturer, student, homework, github, now, db, monkeypatch):
    monkeypatch.setattr(same_work, "MAX_UNPACKED", 5)
    hand_in(student, homework, ("work.zip", repository()))
    send(lecturer, homework, excel(LINE))
    row = db.query(models.Submission).one()
    assert row.imported and row.aside.filename == "work.zip"


def test_importing_again_brings_the_newest_version_until_there_is_a_grade(lecturer, homework, github, now, db):
    table = excel([[NOA, "https://github.com/noa/stack"]])
    send(lecturer, homework, table)
    before = db.query(models.Submission.stored_path).scalar()
    github.sites["noa/stack"] = repository(**{"main.py": "second = 2"})
    send(lecturer, homework, table)
    row = db.query(models.Submission).one()
    assert "second = 2" in row.extracted_text and row.stored_path != before and uploads.path_of(before) is None
    version = submissions(lecturer, homework)[NOA]["version"]
    assert lecturer.post(f"/api/submissions/{row.id}/grade", json={"grade": 90, "approved": True, "version": version}).status_code == 200
    send(lecturer, homework, table)
    assert rows(lecturer, homework)[0]["message"] == "This submission already has a grade, so it was not replaced"


def test_imported_work_is_not_called_late(lecturer, homework, github, now):
    """The due date has passed. We know when the lecturer brought the work, and not when the student finished it."""
    send(lecturer, homework, excel([[NOA, "https://github.com/noa/stack"]]))
    report = openpyxl.load_workbook(io.BytesIO(lecturer.get(f"/api/assignments/{homework}/grades-report").content)).active
    late = next(row[4].value for row in report.iter_rows(min_row=2) if row[1].value == NOA)
    assert late in (None, "")


def test_the_ai_reads_the_repository(lecturer, homework, github, gemini):  # noqa: F811
    send(lecturer, homework, excel([[NOA, "https://github.com/noa/stack"]]))
    gemini.run()
    work = submissions(lecturer, homework)[NOA]
    assert work["ai_status"] == "reviewed" and work["llm_grade"] == "77" and not work["final_grade_approved"]
    assert "class Stack" in gemini.prompts[0][0]["text"]


@pytest.mark.parametrize("name, content, status", [("a.pdf", b"x", 415), ("a.xls", b"x", 415), ("a.xlsx", b"not a zip", 422), ("a.csv", b"", 422), ("a.csv", b"\n\n", 422),
                                                   ("a.csv", b"name,work\nNobody,none\n", 422), ("a.csv", b"a,b\n" * 501, 413)])
def test_a_file_that_cannot_be_used(lecturer, homework, github, now, name, content, status):
    assert send(lecturer, homework, content, name).status_code == status
    assert rows(lecturer, homework) == [] and github.asked == []


def test_a_table_that_unpacks_to_a_huge_one(lecturer, homework, github, now, monkeypatch):
    monkeypatch.setattr(import_table, "MAX_UNPACKED", 1000)
    assert send(lecturer, homework, excel([[NOA, "https://github.com/noa/stack"]])).status_code == 422


def test_who_may_import(app, student, outsider, other_lecturer, homework, github, now):
    for client, status in ((app, 401), (student, 403), (outsider, 403), (other_lecturer, 403)):
        assert send(client, homework, excel([[NOA, "https://github.com/noa/stack"]])).status_code == status
        assert client.get(f"/api/assignments/{homework}/import").status_code == status
    assert github.asked == []


def test_one_file_at_a_time(lecturer, homework, github, monkeypatch):
    waiting = []
    monkeypatch.setattr(ai, "background", lambda function, *args: waiting.append((function, args)))
    table = excel([[NOA, "https://github.com/noa/stack"]])
    assert send(lecturer, homework, table).json()["rows"][0]["state"] == "waiting"
    assert send(lecturer, homework, table).status_code == 409
    function, args = waiting.pop(0)
    function(*args)
    assert lecturer.get(f"/api/assignments/{homework}/import").json()["state"] == "done"
    assert send(lecturer, homework, table).status_code == 200


def test_two_files_that_arrive_together(lecturer, homework, github, monkeypatch):
    """Only one of them starts. The reading of both ends at the same moment."""
    started, together, plan = [], threading.Barrier(2, timeout=20), imports.ImportJob.plan
    monkeypatch.setattr(ai, "background", lambda function, *args: started.append(function))

    def planned(*args):
        job = plan(*args)
        together.wait()
        return job
    monkeypatch.setattr(imports.ImportJob, "plan", planned)
    table = excel([[NOA, "https://github.com/noa/stack"]])
    with ThreadPoolExecutor(2) as pool:
        answers = list(pool.map(lambda _: send(lecturer, homework, table).status_code, range(2)))
    assert sorted(answers) == [200, 409] and len(started) == 1


def test_a_student_who_left_meanwhile(lecturer, homework, github, monkeypatch, db):
    waiting = []
    monkeypatch.setattr(ai, "background", lambda function, *args: waiting.append((function, args)))
    send(lecturer, homework, excel([[NOA, "https://github.com/noa/stack"]]))
    lecturer.delete(f"/api/courses/{COURSE}/students/{NOA}")
    function, args = waiting.pop(0)
    before = set(uploads.ROOT.glob("import-*"))
    function(*args)
    assert rows(lecturer, homework)[0]["state"] == "kept" and submissions(lecturer, homework) == {}
    assert set(uploads.ROOT.glob("import-*")) == before  # no file is left behind


# ---- what the reviewer reads

def test_a_large_repository_is_read_to_its_end(lecturer, homework, github, gemini, db):  # noqa: F811
    """The database keeps the first 45,000 characters. The review reads the rest from the file."""
    filler = "\n".join(f"value_{n} = {n}" for n in range(9000))
    github.sites["noa/stack"] = repository(**{"a.py": filler, "z.py": "def the_last_function(): pass", "package-lock.json": "{}" * 50, "data.json": "[]", "README.md": "read me first"})
    send(lecturer, homework, excel([[NOA, "https://github.com/noa/stack"]]))
    gemini.run()
    kept, sent = db.query(models.Submission).one().extracted_text, gemini.prompts[0][0]["text"]
    assert len(kept) == uploads.MAX_TEXT and "the_last_function" not in kept and "the_last_function" in sent
    places = [sent.index(f"### project-abc123/{name}") for name in ("README.md", "a.py", "z.py", "data.json")]
    assert places == sorted(places) and "{}{}" not in sent and "package-lock.json (NOT INCLUDED)" in sent


def assess(criteria, answer="def push(self, x):\n    self.items.append(x)", score=10):
    return Assessment.read(json.dumps({"score": score, "review": "ok", "criteria": criteria}), answer).view()


def test_a_quote_that_is_not_in_the_work_is_removed_and_marked():
    real, invented = "self.items.append( x )", "def pop(self): return 1"
    first, second, third = assess([{"name": "a", "evidence": [real, invented]}, {"name": "b", "evidence": [invented]}, {"name": "c", "evidence": "x"}])["criteria"]
    assert first["evidence"] == [real] and first["unproved"] is False
    assert second["evidence"] == [] and second["unproved"] is True
    assert third["evidence"] == [] and third["unproved"] is False


def test_without_text_nothing_is_said_about_the_quotes():
    """A photo of a notebook: we cannot look for the words, so we do not judge them."""
    criterion, = assess([{"name": "a", "evidence": ["from the photo"]}], answer="")["criteria"]
    assert criterion["evidence"] == ["from the photo"] and "unproved" not in criterion


@pytest.mark.parametrize("points, total", [([(40, 60), (30, 40)], 70), ([(5, 10)], 10), ([(40, 60), (None, 40)], 10), ([(70, 60), (30, 40)], 90), ([], 10)])
def test_the_server_adds_up_a_full_breakdown(points, total):
    assert assess([{"name": "c", "score": score, "max_score": most} for score, most in points])["score"] == total


def test_points_above_the_maximum_are_corrected_and_marked():
    """Gemini once gave 24 points out of 20."""
    first, second = assess([{"name": "a", "score": 24, "max_score": 20}, {"name": "b", "score": 80, "max_score": 80}])["criteria"]
    assert first["score"] == 20 and first["corrected"] is True and "corrected" not in second


def test_the_reviewer_knows_which_files_it_does_not_get(lecturer, homework, github, now, monkeypatch):
    """Gemini once gave full points for a pyproject.toml that nobody had sent to it."""
    asked = []
    monkeypatch.setattr(ai, "ready", lambda: True)
    monkeypatch.setattr(ai, "generate", lambda parts, **options: asked.append(parts[0]["text"]) or json.dumps({"score": 80, "review": "Good"}))
    github.sites["noa/stack"] = repository(**{"main.py": "x = 1\n", "pyproject.toml": "[project]\nname = 'stack'\n", "app.jar": "binary",
                                              "node_modules/a.js": "tool"})
    send(lecturer, homework, excel([[NOA, "github.com/noa/stack"]]))
    text = asked[0]
    assert "name = 'stack'" in text and "project-abc123/app.jar (NOT INCLUDED)" in text and "node_modules" not in text
    assert "project-abc123/main.py\n" in text and "main.py (NOT INCLUDED)" not in text and "pyproject.toml (NOT INCLUDED)" not in text


def test_the_links_may_be_on_another_sheet():
    book = openpyxl.Workbook()
    book.active.append(["Assignment 4, submissions"])
    for title, row in (("Empty", []), ("Links", [NOA, "https://github.com/noa/stack"]), ("Old", [OMER, "https://github.com/omer/old"])):
        book.create_sheet(title).append(row)
    output = io.BytesIO()
    book.save(output)
    [(number, cells)] = import_table.read_table("class.xlsx", output.getvalue())
    assert cells[:2] == [NOA, "https://github.com/noa/stack"] and not any(cells[2:])


def test_a_cell_that_excel_calculated():
    """Excel keeps the formula and its result. The result is what the lecturer sees."""
    table, changed = excel([["=Sheet2!A2", '=HYPERLINK("https://github.com/noa/stack","My work")', "=1/0"]]), io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(table)) as before, zipfile.ZipFile(changed, "w") as after:
        for entry in before.infolist():
            content = before.read(entry).decode()
            for result in ("Noa Student", "My work"):
                content = content.replace("<v></v>", f"<v>{result}</v>", 1).replace("<v />", f"<v>{result}</v>", 1).replace("<v/>", f"<v>{result}</v>", 1)
            after.writestr(entry, content.replace("<c r=", '<c t="str" r='))
    [(number, cells)] = import_table.read_table("class.xlsx", changed.getvalue())
    assert cells[0] == "Noa Student" and Repository.in_cells(cells) == ("noa", "stack", "")


def test_the_doubts_about_a_criterion_do_not_reach_the_student():
    review_text = json.dumps({"score": 90, "review": "Good", "criteria": [{"name": "Push", "score": 20, "unproved": True, "corrected": True}]})
    assert json.loads(views.without_score(review_text)) == {"review": "Good", "criteria": [{"name": "Push", "score": 20}]}
