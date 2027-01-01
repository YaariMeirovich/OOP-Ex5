"""The training zone: its questions, one class for each way to answer, and the answers of the students.

All kinds are in one table, and the column kind chooses the class when a row is read. To add a kind, write one more class
here and its answer form in frontend/js/practice.js: the routes and the prompt to Gemini follow the classes."""
from sqlalchemy import JSON, Boolean, Column, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship

from backend.core.models.base import Base, children, utcnow


class PracticeQuestion(Base):
    """What every question has. A question of the database is always one of the kinds below."""
    __tablename__ = "practice_questions"
    __table_args__ = {"sqlite_autoincrement": True}
    id = Column(Integer, primary_key=True)
    course_id = Column(String(40), ForeignKey("courses.course_id"), nullable=False, index=True)
    student_email = Column(String(254), index=True)  # made by this student for themselves. None = for the whole course
    kind = Column(String(10), nullable=False)
    question = Column(Text, nullable=False)
    options = Column(JSON)                        # only for choice
    correct_option = Column(Integer)              # index in options
    solution = Column(Text, nullable=False)       # leaves the server only after an answer, or when the student asks
    source = Column(String(200), nullable=False, default="")  # the title of the lecture or the assignment
    session_id = Column(Integer, ForeignKey("sessions.id", ondelete="SET NULL"))
    slide = Column(Integer)
    by_ai = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)

    course = relationship("Course", back_populates="practice_questions")
    answers = children("PracticeAnswer", "question_row")
    hints = children("PracticeHint", "question_row")
    __mapper_args__ = {"polymorphic_on": kind}

    prompt_hint = ""        # how the kind is described to Gemini
    takes_photo = False     # a page of the notebook or a screenshot is an answer
    checked_by_ai = True    # False: the server knows the right answer by itself

    @staticmethod
    def of_kind(kind: str) -> type["PracticeQuestion"]:
        """The class of a kind. KeyError when there is no such kind."""
        return PracticeQuestion.__mapper__.polymorphic_map[kind].class_

    @staticmethod
    def kinds() -> list[str]:
        return list(PracticeQuestion.__mapper__.polymorphic_map)

    @classmethod
    def extra_fields(cls, item: dict) -> dict:
        """The fields that only this kind has, from what Gemini wrote. ValueError when they are not usable."""
        return {}

    def answer_for(self, student_email: str) -> "PracticeAnswer | None":
        return next((row for row in self.answers if row.student_email == student_email), None)


class ChoiceQuestion(PracticeQuestion):
    """The student chooses one of a few options."""
    __mapper_args__ = {"polymorphic_identity": "choice"}
    prompt_hint = "2 to 5 options, one correct"
    checked_by_ai = False

    @classmethod
    def extra_fields(cls, item: dict) -> dict:
        options, correct = [str(option).strip()[:300] for option in item.get("options") or []], item.get("correct_option")
        if (
            not 2 <= len(options) <= 6
            or len(set(options)) != len(options)
            or type(correct) is not int
            or not 0 <= correct < len(options)
        ):
            raise ValueError("options")
        return {"options": options, "correct_option": correct}

    def has_option(self, option: int | None) -> bool:
        return option is not None and 0 <= option < len(self.options)

    def result_of(self, option: int) -> str:
        return "right" if option == self.correct_option else "wrong"


class CodeQuestion(PracticeQuestion):
    """The student writes code in a code window."""
    __mapper_args__ = {"polymorphic_identity": "code"}
    prompt_hint = "the student writes code in an editor"


class TextQuestion(PracticeQuestion):
    """A short answer in words."""
    __mapper_args__ = {"polymorphic_identity": "text"}
    prompt_hint = "a short written answer"
    takes_photo = True


class MathQuestion(PracticeQuestion):
    """Solved on paper: a photo of the page, or text with math signs."""
    __mapper_args__ = {"polymorphic_identity": "math"}
    prompt_hint = "the student solves it on paper and photographs the page"
    takes_photo = True


class PracticeAnswer(Base):
    """The last answer of a student to a question. Shown to nobody else. A photo is checked and not kept."""
    __tablename__ = "practice_answers"
    __table_args__ = (UniqueConstraint("question_id", "student_email"),)
    id = Column(Integer, primary_key=True)
    question_id = Column(Integer, ForeignKey("practice_questions.id"), nullable=False)
    student_email = Column(String(254), nullable=False, index=True)
    option = Column(Integer)
    text = Column(Text, nullable=False, default="")
    result = Column(String(10))                   # right, partly or wrong. None = not checked
    opened = Column(Boolean, nullable=False, default=False)  # the student has seen the solution
    feedback = Column(Text, nullable=False, default="")
    updated_at = Column(DateTime, nullable=False, default=utcnow)

    question_row = relationship("PracticeQuestion", back_populates="answers")


class PracticeHint(Base):
    """One hint that a student asked for. The next one of the same question goes a step further."""
    __tablename__ = "practice_hints"
    id = Column(Integer, primary_key=True)
    question_id = Column(Integer, ForeignKey("practice_questions.id"), nullable=False, index=True)
    student_email = Column(String(254), nullable=False)
    text = Column(Text, nullable=False)

    question_row = relationship("PracticeQuestion", back_populates="hints")


class TutorMessage(Base):
    """One message in the chat of a student with the AI. Shown to nobody else, and deleted when the student starts a new chat."""
    __tablename__ = "tutor_messages"
    __table_args__ = (Index("ix_tutor_messages_chat", "course_id", "student_email"),)
    id = Column(Integer, primary_key=True)
    course_id = Column(String(40), ForeignKey("courses.course_id"), nullable=False)
    student_email = Column(String(254), nullable=False)
    by_ai = Column(Boolean, nullable=False)
    text = Column(Text, nullable=False)
    created_at = Column(DateTime, nullable=False, default=utcnow)

    course = relationship("Course", back_populates="tutor_messages")
