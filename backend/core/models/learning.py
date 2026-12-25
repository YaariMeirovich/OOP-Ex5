"""The learning loop: prepare, note, practise, plan the next class."""
from sqlalchemy import JSON, Boolean, Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship

from backend.core.models.base import Base, children, utcnow


class Prep(Base):
    """What to do before the next class. Starting a lecture closes the open one and links it to the lecture."""
    __tablename__ = "preps"
    __table_args__ = {"sqlite_autoincrement": True}  # plan topics remember this number, so it is never reused
    id = Column(Integer, primary_key=True)
    course_id = Column(String(40), ForeignKey("courses.course_id"), nullable=False, index=True)
    goal = Column(String(300), nullable=False)
    resource_url = Column(Text)
    topics = Column(JSON, nullable=False, default=list)
    is_open = Column(Boolean, nullable=False, default=True)
    session_id = Column(Integer, ForeignKey("sessions.id", ondelete="SET NULL"))
    created_at = Column(DateTime, nullable=False, default=utcnow)

    course = relationship("Course", back_populates="preps")
    responses = children("PrepResponse", "prep")


class PrepResponse(Base):
    __tablename__ = "prep_responses"
    __table_args__ = (UniqueConstraint("prep_id", "student_email"),)
    id = Column(Integer, primary_key=True)
    prep_id = Column(Integer, ForeignKey("preps.id"), nullable=False)
    student_email = Column(String(254), nullable=False)
    needs = Column(JSON, nullable=False, default=list)  # indexes of topics the student needs help with

    prep = relationship("Prep", back_populates="responses")


class Note(Base):
    """A private note. No route shows it, or that it exists, to anybody but its author."""
    __tablename__ = "notes"
    __table_args__ = (UniqueConstraint("session_id", "student_email", "slide"),)
    id = Column(Integer, primary_key=True)
    session_id = Column(Integer, ForeignKey("sessions.id"), nullable=False)
    student_email = Column(String(254), nullable=False, index=True)
    slide = Column(Integer, nullable=False, default=0)  # 0 = the whole lecture
    text = Column(Text, nullable=False, default="")
    bookmark = Column(Boolean, nullable=False, default=False)
    version = Column(Integer, nullable=False, default=1)  # detects two open tabs
    updated_at = Column(DateTime, nullable=False, default=utcnow)

    session = relationship("Session", back_populates="notes")


class LectureVisit(Base):
    """Which slides a student has opened, so that student finds the place to continue. Shown to nobody else."""
    __tablename__ = "lecture_visits"
    __table_args__ = (UniqueConstraint("session_id", "student_email"),)
    id = Column(Integer, primary_key=True)
    session_id = Column(Integer, ForeignKey("sessions.id"), nullable=False)
    student_email = Column(String(254), nullable=False, index=True)
    slides = Column(JSON, nullable=False, default=list)        # numbers of the opened slides, in order
    seen_at = Column(DateTime, nullable=False, default=utcnow)  # the last sign of this visit
    since = Column(DateTime)                                   # the end of the visit before it
    summary_seen = Column(Boolean, nullable=False, default=False)
    finished = Column(Boolean, nullable=False, default=False)  # the student said: nothing more to do here

    session = relationship("Session", back_populates="visits")


class PracticeAttempt(Base):
    """One row per student and question: the first answer is kept, later tries are only counted."""
    __tablename__ = "practice_attempts"
    __table_args__ = (UniqueConstraint("poll_id", "student_email"),)
    id = Column(Integer, primary_key=True)
    poll_id = Column(Integer, ForeignKey("polls.id"), nullable=False)
    student_email = Column(String(254), nullable=False, index=True)
    first_option = Column(Integer, nullable=False)
    last_option = Column(Integer, nullable=False)
    tries = Column(Integer, nullable=False, default=1)
    solved = Column(Boolean, nullable=False, default=False)
    revealed = Column(Boolean, nullable=False, default=False)

    poll = relationship("Poll", back_populates="practice_attempts")


class SlideLook(Base):
    """What a student decided about a slide of "Worth another look". No row: nothing was decided. Shown to nobody else."""
    __tablename__ = "slide_looks"
    __table_args__ = (UniqueConstraint("session_id", "student_email", "slide"),)
    id = Column(Integer, primary_key=True)
    session_id = Column(Integer, ForeignKey("sessions.id"), nullable=False)
    student_email = Column(String(254), nullable=False, index=True)
    slide = Column(Integer, nullable=False)       # 0 = the lecture itself
    cleared = Column(JSON, nullable=False, default=list)  # the reasons that were marked as clear; a new one lists it again
    before = Column(JSON, nullable=False, default=list)   # the same before the last "Clear now", for Undo
    version = Column(Integer, nullable=False, default=0)  # detects two open tabs

    session = relationship("Session", back_populates="looks")


class SlideRequest(Base):
    """A student asked to go over a slide in class. The lecturer sees a number from 3 requests up, never who asked.

    Why the slide was not clear is not known here."""
    __tablename__ = "slide_requests"
    __table_args__ = (UniqueConstraint("session_id", "student_email", "slide"),)
    id = Column(Integer, primary_key=True)
    session_id = Column(Integer, ForeignKey("sessions.id"), nullable=False)
    student_email = Column(String(254), nullable=False, index=True)
    slide = Column(Integer, nullable=False)       # 0 = the lecture itself
    created_at = Column(DateTime, nullable=False, default=utcnow)  # a topic that was covered later answers the request

    session = relationship("Session", back_populates="requests")


class QuestionRetry(Base):
    """A class question tried again alone, without the approval of the lecturer. Never counted in any class total."""
    __tablename__ = "question_retries"
    __table_args__ = (UniqueConstraint("poll_id", "student_email"),)
    id = Column(Integer, primary_key=True)
    poll_id = Column(Integer, ForeignKey("polls.id"), nullable=False)
    student_email = Column(String(254), nullable=False, index=True)
    last_option = Column(Integer)
    tries = Column(Integer, nullable=False, default=0)
    solved = Column(Boolean, nullable=False, default=False)
    revealed = Column(Boolean, nullable=False, default=False)

    poll = relationship("Poll", back_populates="retries")


class PlanItem(Base):
    """A topic the lecturer chose to bring back in class. The label is the lecturer's own wording."""
    __tablename__ = "plan_items"
    __table_args__ = (UniqueConstraint("course_id", "kind", "source_id"),
                      {"sqlite_autoincrement": True})  # an open editor must never reach a newer topic
    id = Column(Integer, primary_key=True)
    course_id = Column(String(40), ForeignKey("courses.course_id"), nullable=False)
    kind = Column(String(10), nullable=False)     # question, poll, lost, asked, prep, practice or own
    source_id = Column(String(40))                # None for the lecturer's own item
    session_id = Column(Integer, ForeignKey("sessions.id", ondelete="SET NULL"))
    slide = Column(Integer)
    label = Column(String(200), nullable=False)
    done = Column(Boolean, nullable=False, default=False)
    covered_at = Column(DateTime)                 # evidence from before this moment does not bring the topic back
    created_at = Column(DateTime, nullable=False, default=utcnow)

    course = relationship("Course", back_populates="plan_items")

    @property
    def place(self) -> tuple[int, int] | None:
        """(lecture, slide) that this topic goes over. A question of one student is its own topic, not the whole slide, and
        without a slide only a request for the whole lecture has a place."""
        if not self.session_id or self.kind == "question" or not (self.slide or self.kind == "asked"):
            return None
        return self.session_id, self.slide or 0
