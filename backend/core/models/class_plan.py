"""The class plan that runs a lecture."""
from sqlalchemy import JSON, Column, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import relationship

from backend.core.models.base import Base, children, utcnow
from backend.core.rules import refuse


class ClassPart(Base):
    """One part of a lecture: a talk, a task with a clock, a question or a break.

    Written before class it has no lecture yet. Starting a lecture takes all waiting parts into it."""
    __tablename__ = "class_parts"
    __table_args__ = {"sqlite_autoincrement": True}  # an old window must never start a newer part
    id = Column(Integer, primary_key=True)
    course_id = Column(String(40), ForeignKey("courses.course_id"), nullable=False, index=True)
    session_id = Column(Integer, ForeignKey("sessions.id"), index=True)
    position = Column(Integer, nullable=False)
    kind = Column(String(10), nullable=False)     # talk, task, question or break
    title = Column(String(300), nullable=False)   # the instruction of a task, the text of a question
    minutes = Column(Integer, nullable=False)
    options = Column(JSON)                        # only a question
    correct_option = Column(Integer)
    status = Column(String(10), nullable=False, default="planned")  # planned, current, done, moved or dropped
    started_at = Column(DateTime)
    ended_at = Column(DateTime)
    clock_ends = Column(DateTime)                 # a task or a break: the same moment on every screen
    slide = Column(Integer)                       # slide on screen when the part started
    poll_id = Column(Integer, ForeignKey("polls.id", ondelete="SET NULL"))
    moved_from = Column(Integer)                  # the part of the earlier lecture that was not reached

    course = relationship("Course", back_populates="parts")
    session = relationship("Session", back_populates="parts")
    signals = children("PartSignal", "part")
    topic = relationship("PartTopic", back_populates="part", uselist=False, cascade="all, delete-orphan", lazy="joined",
                         passive_deletes=True)

    def require_waiting(self):
        if self.status != "planned":
            refuse(409, "PART_STARTED", "This part already started or was left out")

    def start(self):
        self.require_waiting()
        self.status, self.started_at, self.slide = "current", utcnow(), self.session.screen_slide

    def end(self):
        self.status, self.ended_at, self.clock_ends = "done", utcnow(), None

    def leave_out(self):
        self.status = "dropped"

    def move_to_next_class(self, position: int) -> "ClassPart":
        """The next class gets its own copy, so this lecture still says that the part was not reached."""
        self.status = "moved"
        return ClassPart(course_id=self.course_id, kind=self.kind, title=self.title, minutes=self.minutes,
                         options=self.options, correct_option=self.correct_option, moved_from=self.id, position=position,
                         topic=self.topic and PartTopic(plan_item_id=self.topic.plan_item_id))

    @property
    def seconds_left(self) -> int | None:
        return self.clock_ends and max(0, round((self.clock_ends - utcnow()).total_seconds()))


class PartTopic(Base):
    """The topic of the plan that a part was made from, whatever its text becomes. A table of its own, so older databases
    still open."""
    __tablename__ = "part_topics"
    part_id = Column(Integer, ForeignKey("class_parts.id", ondelete="CASCADE"), primary_key=True)
    plan_item_id = Column(Integer, ForeignKey("plan_items.id", ondelete="CASCADE"), nullable=False, index=True)

    part = relationship("ClassPart", back_populates="topic")


class PartSignal(Base):
    """What a student pressed during a task. The lecturer sees totals only, and only from MIN_GROUP students."""
    __tablename__ = "part_signals"
    __table_args__ = (UniqueConstraint("part_id", "student_email"),)
    id = Column(Integer, primary_key=True)
    part_id = Column(Integer, ForeignKey("class_parts.id"), nullable=False)
    student_email = Column(String(254), nullable=False)
    state = Column(String(10), nullable=False)    # done, more or stuck

    part = relationship("ClassPart", back_populates="signals")
