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
    assignments = children("Assignment", "course")
    students = children("StudentCourse", "course")
    notifications = children("Notification", "course")
    join_requests = children("JoinRequest", "course")
    preps = children("Prep", "course")
    plan_items = children("PlanItem", "course")
    promises = children("Promise", "course")
    parts = children("ClassPart", "course")


class StudentCourse(Base):
    __tablename__ = "student_courses"
    __table_args__ = (UniqueConstraint("student_email", "course_id"),)
    id = Column(Integer, primary_key=True)
    student_email = Column(String(254), nullable=False)
    course_id = Column(String(40), ForeignKey("courses.course_id"), nullable=False, index=True)

    course = relationship("Course", back_populates="students")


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
