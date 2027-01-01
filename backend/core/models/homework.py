"""Assignments and submissions.

What may happen to a submission is written here once: a new version arrives (put_version), and the lecturer approves its
grade, saves a draft of it or asks for a revision. The routes in backend/homework check who asks and call these methods."""
from datetime import datetime

from sqlalchemy import JSON, Boolean, Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import deferred, relationship

from backend.core.models.base import Base, children, utcnow


class Assignment(Base):
    __tablename__ = "assignments"
    __table_args__ = {"sqlite_autoincrement": True}  # an open page must never send work to a newer assignment
    id = Column(Integer, primary_key=True)
    course_id = Column(String(40), ForeignKey("courses.course_id"), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=False, default="")
    due_date = Column(String(20), nullable=False)
    rubric = Column(Text, nullable=False, default="")
    reference_name = Column(String(255))
    reference_path = Column(Text)
    reference_text = deferred(Column(Text, nullable=False, default=""))  # long, so a list of assignments does not read it
    reference_note = Column(Text)
    comparison_report = Column(Text)              # JSON, lecturer only
    comparison_at = Column(DateTime)

    course = relationship("Course", back_populates="assignments")
    submissions = children("Submission", "assignment")
    email_updates = children("EmailUpdate", "assignment")

    def put_file(self, stored: tuple[str, str, str, str | None] | None) -> str | None:
        """(path, name, text, note) of the new file, or None to remove it. Returns a file that nobody needs any more."""
        unused = self.reference_path
        self.reference_path, self.reference_name, self.reference_text, self.reference_note = stored or (None, None, "", None)
        return unused


class Submission(Base):
    __tablename__ = "submissions"
    __table_args__ = (UniqueConstraint("assignment_id", "student_email"), {"sqlite_autoincrement": True})
    MAX_HISTORY = 10  # approved versions that are remembered
    IMPORTED = "import"  # how the name of a file starts when the lecturer brought it from a table (homework/imports.py)
    # the same, when the student had handed in before the lecturer. No new column, so older databases open
    IMPORTED_SECOND = "import-second"
    id = Column(Integer, primary_key=True)
    assignment_id = Column(Integer, ForeignKey("assignments.id"), nullable=False)
    student_email = Column(String(254), nullable=False)
    filename = Column(String(255), nullable=False)
    stored_path = Column(Text, nullable=False)
    extracted_text = deferred(Column(Text, nullable=False, default=""))  # the same, for the works of a whole class
    extraction_note = Column(Text)
    submitted_at = Column(DateTime, nullable=False, default=utcnow)
    ai_status = Column(String(32), nullable=False, default="pending")
    ai_error = Column(Text)
    llm_review = Column(Text)                     # JSON review; shown to students only after approval
    llm_grade = Column(String(10))                # suggestion, or the lecturer's value once approved
    final_grade_approved = Column(Boolean, nullable=False, default=False)
    feedback = Column(Text)                       # the lecturer's own words; for this student only, after approval
    # Targeted revision: {"items": [{"text", "done", "note"}], "due_date"}; None = no revision requested
    revision = Column(JSON)
    # Earlier approved versions, oldest first: [{"grade", "review", "feedback", "text", "filename", "submitted_at"}]
    history = Column(JSON, nullable=False, default=list)

    assignment = relationship("Assignment", back_populates="submissions")
    held = relationship("HeldGrade", back_populates="submission", uselist=False, cascade="all, delete-orphan", lazy="selectin")
    aside = relationship("SetAsideWork", back_populates="submission", uselist=False, cascade="all, delete-orphan")

    @property
    def imported(self) -> bool:
        """The lecturer brought it from a table. We do not know when the student finished, so it is never called late."""
        return (self.stored_path or "").startswith(self.IMPORTED + "-")

    @property
    def lecturer_decides(self) -> bool:
        """The lecturer brought this work and its grade is not out, so other work of the student does not take its place.

        After the grade is out the student may hand in a new version, for example after a revision request."""
        return self.imported and not self.published

    @property
    def lecturer_was_first(self) -> bool:
        """The student is told that this work is already here. When the student was first, nobody is told anything."""
        return self.lecturer_decides and not self.stored_path.startswith(self.IMPORTED_SECOND + "-")

    def set_aside(self, filename: str, stored_path: str, submitted_at: datetime) -> str | None:
        """Keep work of the student that does not count, because the lecturer brought other work. Only the newest one is kept.

        Returns a file that nobody needs any more."""
        unused = self.aside.stored_path if self.aside else None
        self.aside = self.aside or SetAsideWork()
        self.aside.filename, self.aside.stored_path, self.aside.submitted_at = filename, stored_path, submitted_at
        return unused

    @property
    def published(self) -> bool:
        """The student may see the grade: the lecturer approved it, and it does not wait for the due date."""
        return self.final_grade_approved and self.held is None

    @property
    def open_revision(self) -> dict | None:
        """The request the student should act on now: only while the published version is still the latest one."""
        return self.revision if self.published else None

    @property
    def answered_revision(self) -> dict | None:
        """The request that the next version answers. It stays open while a version that answers it waits for a grade."""
        if self.published:
            return self.revision
        return self.history[-1]["revision"] if self.history else None

    @property
    def due(self) -> str | None:
        """When this version was due: the date of the assignment, or of the revision it answers. None: the lecturer asked for
        a revision and gave no date, so it is never late."""
        asked = self.history[-1]["revision"] if self.history else None
        return asked.get("due_date") if asked else self.assignment.due_date

    @property
    def grade_that_counts(self) -> str | None:
        """While a new version waits, the last approved grade still counts."""
        if self.final_grade_approved:
            return self.llm_grade
        return self.history[-1]["grade"] if self.history else None

    def put_version(self, filename: str, stored_path: str, text: str, note: str | None, answer: dict | None = None) -> str | None:
        """The student handed in. A published version moves to the history with the answer to its revision request, and any
        other one is replaced. Returns a file that nobody needs any more.

        The new version starts clean: no review, no grade, no approval."""
        unused = self.stored_path
        if self.published:
            unused = self.archive(answer)
        elif self.history:  # still answering the same request
            self.history = self.history[:-1] + [{**self.history[-1], "revision": answer}]
        self.held = None
        self.filename, self.stored_path, self.extracted_text, self.extraction_note = filename, stored_path, text, note
        self.submitted_at = utcnow()
        self.llm_review = self.llm_grade = self.feedback = self.revision = None
        self.final_grade_approved = False
        return unused

    def archive(self, answer: dict | None) -> str | None:
        """Only the newest entry of the history keeps its text and file, because only that one is compared with the new
        version."""
        older, unused = [dict(version) for version in self.history], None
        if older:
            unused = older[-1]["stored_path"]
            older[-1].update(stored_path=None, text="")
        self.history = (older + [{
            "grade": self.llm_grade, "review": self.llm_review, "feedback": self.feedback, "text": self.extracted_text,
            "filename": self.filename, "stored_path": self.stored_path,
            "submitted_at": self.submitted_at.isoformat() + "Z", "revision": answer}])[-self.MAX_HISTORY:]
        return unused

    def approve(self, grade: int, due: datetime):
        """Until the due date the student does not see the grade (HeldGrade). A grade that is already out never goes back."""
        waits = not self.published and utcnow() <= due
        self.llm_grade, self.final_grade_approved = str(grade), True
        self.held = (self.held or HeldGrade()) if waits else None

    def save_draft(self, grade: int):
        """The lecturer keeps a grade without approving it, or takes an approval back."""
        self.llm_grade, self.final_grade_approved = str(grade), False
        self.held = self.revision = None

    def ask_for_revision(self, items: list[str], due_date: str | None):
        self.revision = {"items": [{"text": text, "done": False} for text in items], "due_date": due_date, "note": ""}


class HeldGrade(Base):
    """An approved grade that the student does not see yet. The row is deleted when the due date passes, and the grade is out.

    A table of its own, so older databases still open, and a grade from before it existed stays published."""
    __tablename__ = "held_grades"
    submission_id = Column(Integer, ForeignKey("submissions.id"), primary_key=True)
    approved_at = Column(DateTime, nullable=False, default=utcnow)

    submission = relationship("Submission", back_populates="held")


class SetAsideWork(Base):
    """What a student handed in when the lecturer brought other work for the same assignment. No page shows it. It is kept
    so that nothing of a student is lost. A table of its own, so older databases still open."""
    __tablename__ = "set_aside_works"
    submission_id = Column(Integer, ForeignKey("submissions.id"), primary_key=True)
    filename = Column(String(255), nullable=False)
    stored_path = Column(Text, nullable=False)
    submitted_at = Column(DateTime, nullable=False)

    submission = relationship("Submission", back_populates="aside")


class EmailUpdate(Base):
    """One email about an assignment to one student. The row stays after sending, so nobody gets the same news twice.

    The words are written only when it is sent (homework/email_updates.py), so nothing private is kept here."""
    __tablename__ = "email_updates"
    __table_args__ = (UniqueConstraint("assignment_id", "email", "kind", "about"),)
    id = Column(Integer, primary_key=True)
    assignment_id = Column(Integer, ForeignKey("assignments.id"), nullable=False)
    email = Column(String(254), nullable=False)
    kind = Column(String(20), nullable=False)     # new_assignment, due_soon, revision_soon, grade or revision
    about = Column(String(40), nullable=False, default="")  # which date or version, so a later one is news again
    state = Column(String(10), nullable=False, default="waiting", index=True)  # waiting, sent, skipped or failed
    tries = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, nullable=False, default=utcnow)

    assignment = relationship("Assignment", back_populates="email_updates")


class EmailOptOut(Base):
    """A person who turned the email updates off. Sign-in codes are always sent."""
    __tablename__ = "email_opt_outs"
    email = Column(String(254), primary_key=True)
