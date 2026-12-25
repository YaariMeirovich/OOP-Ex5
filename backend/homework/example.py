"""An invented homework for the local demo, so the approved versions and the text comparison have something to show.

Every name and answer is invented, the title says so, and nothing here came from an AI. The public test site does not
get it: its visitors cannot upload. The texts are in core/example_texts.py."""
import uuid
from datetime import timedelta

from backend.core import models
from backend.core.example_texts import EN
from backend.homework import uploads
from backend.homework.assignments import archive


def add(session_factory, course_id: str, students: list[str], words=EN):
    """students = three emails: a corrected version that was approved, one approved at once, and one that still waits."""
    now = models.utcnow()
    first, better, linked = words.homework_files
    with session_factory.begin() as db:
        homework = models.Assignment(course_id=course_id, title=words.homework_title, due_date=str((now - timedelta(days=1)).date()),
                                     description=words.homework_text)
        db.add(homework)
        db.flush()
        corrected, approved, _waiting = (
            submit(db, homework, email, text, now - timedelta(days=4 - number))
            for number, (email, text) in enumerate(zip(students, (first, linked, first))))
        approve(corrected, "75", words.feedback_first)
        archive(corrected, {"items": [{"text": point, "done": True, "note": ""} for point in words.checklist], "due_date": None})
        corrected.stored_path = keep(better)
        corrected.extracted_text, corrected.submitted_at = better, now - timedelta(days=2)
        approve(corrected, "95", words.feedback_better)
        approve(approved, "90", words.feedback_linked)


def keep(text: str) -> str:
    uploads.ROOT.mkdir(parents=True, exist_ok=True)
    name = f"submission-{uuid.uuid4().hex}.py"
    (uploads.ROOT / name).write_text(text, encoding="utf-8")
    return name


def submit(db, homework, email, text, moment) -> models.Submission:
    work = models.Submission(assignment_id=homework.id, student_email=email, filename="stack.py", submitted_at=moment,
                             stored_path=keep(text), extracted_text=text,
                             ai_status="pending_configuration", history=[])
    db.add(work)
    db.flush()
    return work


def approve(work, grade: str, feedback: str):
    work.llm_grade, work.feedback, work.final_grade_approved = grade, feedback, True
