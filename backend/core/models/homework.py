"""Assignments and submissions."""
from sqlalchemy import JSON, Boolean, Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship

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
    reference_text = Column(Text, nullable=False, default="")
    reference_note = Column(Text)
    comparison_report = Column(Text)              # JSON, lecturer only
    comparison_at = Column(DateTime)

    course = relationship("Course", back_populates="assignments")
    submissions = children("Submission", "assignment")
    email_updates = children("EmailUpdate", "assignment")


class Submission(Base):
    __tablename__ = "submissions"
    __table_args__ = (UniqueConstraint("assignment_id", "student_email"), {"sqlite_autoincrement": True})
    id = Column(Integer, primary_key=True)
    assignment_id = Column(Integer, ForeignKey("assignments.id"), nullable=False)
    student_email = Column(String(254), nullable=False)
    filename = Column(String(255), nullable=False)
    stored_path = Column(Text, nullable=False)
    extracted_text = Column(Text, nullable=False, default="")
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

    @property
    def published(self) -> bool:
        """The student may see the grade: the lecturer approved it, and it does not wait for the due date."""
        return self.final_grade_approved and self.held is None

    @property
    def open_revision(self) -> dict | None:
        """The request the student should act on now: only while the published version is still the latest one."""
        return self.revision if self.published else None


class HeldGrade(Base):
    """An approved grade that the student does not see yet. The row is deleted when the due date passes, and the grade is out.

    A table of its own, so older databases still open, and a grade from before it existed stays published."""
    __tablename__ = "held_grades"
    submission_id = Column(Integer, ForeignKey("submissions.id"), primary_key=True)
    approved_at = Column(DateTime, nullable=False, default=utcnow)

    submission = relationship("Submission", back_populates="held")


class EmailUpdate(Base):
    """One email about an assignment to one student. The row stays after sending, so nobody gets the same news twice.

    The words are written only when it is sent (homework/email_updates.py), so nothing private is kept here."""
    __tablename__ = "email_updates"
    __table_args__ = (UniqueConstraint("assignment_id", "email", "kind", "about"),)
    id = Column(Integer, primary_key=True)
    assignment_id = Column(Integer, ForeignKey("assignments.id"), nullable=False)
    email = Column(String(254), nullable=False)
    kind = Column(String(20), nullable=False)     # new_assignment, due_soon, grade or revision
    about = Column(String(40), nullable=False, default="")  # which date or version, so a later one is news again
    state = Column(String(10), nullable=False, default="waiting", index=True)  # waiting, sent, skipped or failed
    tries = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, nullable=False, default=utcnow)

    assignment = relationship("Assignment", back_populates="email_updates")


class EmailOptOut(Base):
    """A person who turned the email updates off. Sign-in codes are always sent."""
    __tablename__ = "email_opt_outs"
    email = Column(String(254), primary_key=True)
