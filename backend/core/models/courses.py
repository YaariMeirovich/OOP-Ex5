"""A course, who is in it, and its notifications."""
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship

from backend.core.models.base import Base, children, utcnow


class Course(Base):
    __tablename__ = "courses"
    id = Column(Integer, primary_key=True)
    course_id = Column(String(40), unique=True, nullable=False)  # e.g. CRS-482913, shared with students
    title = Column(String(100), nullable=False)
    description = Column(Text, nullable=False, default="")
    lecturer_email = Column(String(254), nullable=False, index=True)

    sessions = children("Session", "course")
    drafts = children("LectureDraft", "course")
    assignments = children("Assignment", "course")
    students = children("StudentCourse", "course")
    notifications = children("Notification", "course")
    join_requests = children("JoinRequest", "course")
    invites = children("CourseInvite", "course")
    link = relationship("CourseLink", back_populates="course", uselist=False, cascade="all, delete-orphan")
    practice_questions = children("PracticeQuestion", "course")
    tutor_messages = children("TutorMessage", "course")
    page = relationship("CoursePage", back_populates="course", uselist=False, cascade="all, delete-orphan")
    trial = relationship("TrialCourse", back_populates="course", uselist=False, cascade="all, delete-orphan")


class StudentCourse(Base):
    __tablename__ = "student_courses"
    __table_args__ = (UniqueConstraint("student_email", "course_id"),)
    id = Column(Integer, primary_key=True)
    student_email = Column(String(254), nullable=False)
    course_id = Column(String(40), ForeignKey("courses.course_id"), nullable=False, index=True)

    course = relationship("Course", back_populates="students")


class TrialCourse(Base):
    """A course that only its lecturer can see, to try the tools on real work. It is chosen when the course is created, for good.

    Its students are TrialStudent rows and never StudentCourse rows, so nothing here can open the course to anybody."""
    __tablename__ = "trial_courses"
    course_id = Column(String(40), ForeignKey("courses.course_id"), primary_key=True)

    course = relationship("Course", back_populates="trial")
    students = children("TrialStudent", "trial")


class TrialStudent(Base):
    """Somebody on the list of a trial course. The person may have no account, so the name is kept here."""
    __tablename__ = "trial_students"
    course_id = Column(String(40), ForeignKey("trial_courses.course_id"), primary_key=True)
    email = Column(String(254), primary_key=True)
    name = Column(String(100), nullable=False, default="")

    trial = relationship("TrialCourse", back_populates="students")


class JoinRequest(Base):
    """Knowing a course ID is not permission. This row gives no access; only StudentCourse does.

    A declined row is kept, so the same student cannot ask again and again."""
    __tablename__ = "join_requests"
    __table_args__ = (UniqueConstraint("student_email", "course_id"),)
    id = Column(Integer, primary_key=True)
    student_email = Column(String(254), nullable=False)
    course_id = Column(String(40), ForeignKey("courses.course_id"), nullable=False, index=True)
    declined = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, nullable=False, default=utcnow)

    course = relationship("Course", back_populates="join_requests")


class CourseInvite(Base):
    """The lecturer added this email before it had an account. The first sign-in with it opens the course."""
    __tablename__ = "course_invites"
    __table_args__ = (UniqueConstraint("email", "course_id"),)
    id = Column(Integer, primary_key=True)
    email = Column(String(254), nullable=False, index=True)
    course_id = Column(String(40), ForeignKey("courses.course_id"), nullable=False, index=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)

    course = relationship("Course", back_populates="invites")


class CourseLink(Base):
    """The invitation link of a course. Without a row there is no link."""
    __tablename__ = "course_links"
    id = Column(Integer, primary_key=True)
    course_id = Column(String(40), ForeignKey("courses.course_id"), nullable=False, unique=True)
    token = Column(String(80), nullable=False, unique=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)

    course = relationship("Course", back_populates="link")


class Notification(Base):
    __tablename__ = "notifications"
    id = Column(Integer, primary_key=True)
    recipient_email = Column(String(254), nullable=False, index=True)
    course_id = Column(String(40), ForeignKey("courses.course_id"), nullable=False, index=True)
    kind = Column(String(40), nullable=False)
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    target_type = Column(String(40), nullable=False, default="course")
    target_id = Column(Integer)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    read_at = Column(DateTime)

    course = relationship("Course", back_populates="notifications")
