"""An invented homework for the local demo, so the approved versions and the text comparison have something to show.

Every name and answer is invented, the title says so, and nothing here came from an AI. The public test site does not
get it: its visitors cannot upload."""
import uuid
from datetime import timedelta

from backend.core import models
from backend.homework import uploads
from backend.homework.assignments import archive

TITLE = "Example homework (invented): a stack"
FIRST = """class Stack:
    def __init__(self):
        self.items = []

    def push(self, item):
        self.items.append(item)

    def pop(self):
        return self.items.pop()
"""
SECOND = FIRST.replace("""        return self.items.pop()
""", """        if not self.items:
            raise IndexError("The stack is empty")
        return self.items.pop()

    def peek(self):
        return self.items[-1] if self.items else None
""")
OTHER = """class LinkedStack:
    def __init__(self):
        self.head = None

    def push(self, value):
        self.head = (value, self.head)

    def pop(self):
        if self.head is None:
            raise IndexError("Nothing to pop")
        value, self.head = self.head
        return value
"""


def add(session_factory, course_id: str, students: list[str]):
    """students = three emails: a corrected version that was approved, one approved at once, and one that still waits."""
    now = models.utcnow()
    with session_factory.begin() as db:
        homework = models.Assignment(course_id=course_id, title=TITLE, due_date=str((now - timedelta(days=1)).date()),
                                     description="Write a stack with push, pop and peek. An empty stack must not crash.\n"
                                                 "Invented for the demo, with invented answers.")
        db.add(homework)
        db.flush()
        corrected, approved, _waiting = (
            submit(db, homework, email, text, now - timedelta(days=4 - number))
            for number, (email, text) in enumerate(zip(students, (FIRST, OTHER, FIRST))))
        approve(corrected, "75", "push works. Look again at an empty stack.")
        archive(corrected, {"items": [{"text": "Handle an empty stack", "done": True, "note": ""},
                                      {"text": "Add peek", "done": True, "note": ""}], "due_date": None})
        corrected.stored_path = keep(SECOND)
        corrected.extracted_text, corrected.submitted_at = SECOND, now - timedelta(days=2)
        approve(corrected, "95", "Both points are fixed.")
        approve(approved, "90", "A good idea to use a linked list.")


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
