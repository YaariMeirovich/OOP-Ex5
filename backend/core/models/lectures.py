"""A lecture and its attendance."""
from sqlalchemy import JSON, Boolean, Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship

from backend.core.models.base import Base, children, utcnow
from backend.core.rules import refuse


class Session(Base):
    """A lecture. AUTOINCREMENT means the number of a deleted lecture is never reused."""
    __tablename__ = "sessions"
    __table_args__ = {"sqlite_autoincrement": True}
    id = Column(Integer, primary_key=True)
    course_id = Column(String(40), ForeignKey("courses.course_id"), nullable=False, index=True)
    title = Column(String(200))
    is_active = Column(Boolean, nullable=False, default=True)
    started_at = Column(DateTime, nullable=False, default=utcnow)
    ended_at = Column(DateTime)

    # Attendance
    attendance_open = Column(Boolean, nullable=False, default=True)
    attendance_round = Column(Integer, nullable=False, default=1)  # grows when check-in is restarted
    photo_token = Column(String(64))              # capability link for the lecturer's phone
    photo_counts = Column(JSON)                   # one AI estimate per photo, e.g. [31, 29, 33]; never summed
    photo_counted_at = Column(DateTime)
    headcount = Column(Integer)                   # number typed or confirmed by the lecturer
    approved_at = Column(DateTime)
    approved_with_discrepancy = Column(Boolean, nullable=False, default=False)

    # Live lecture
    slide = Column(Integer, nullable=False, default=1)
    slide_count = Column(Integer, nullable=False, default=0)
    max_slide = Column(Integer, nullable=False, default=1)  # students may look back, never ahead, until the end
    zoom_url = Column(Text)
    zoom_meeting_id = Column(String(40), index=True)

    # Summaries
    ai_summary = Column(Text)                     # recording summary, editable by the lecturer
    transcript_summary = Column(Text)             # from a verified Zoom transcript webhook

    course = relationship("Course", back_populates="sessions")
    attendance_records = children("AttendanceRecord", "session")
    polls = children("Poll", "session")
    forum_posts = children("ForumPost", "session")
    slide_pulses = children("SlidePulse", "session")
    notes = children("Note", "session")
    class_list = relationship("ClassList", back_populates="session", uselist=False, cascade="all, delete-orphan")
    exceptions = children("AttendanceException", "session")
    visits = children("LectureVisit", "session")
    looks = children("SlideLook", "session")
    requests = children("SlideRequest", "session")
    parts = children("ClassPart", "session")

    # ---- Rules of the state ----
    def require_live(self):
        if not self.is_active:
            refuse(409, "ENDED", "This lecture has ended")

    def end(self):
        """Polls with a closing time of their own go on after the lecture."""
        self.is_active = self.attendance_open = False
        self.photo_token, self.ended_at = None, utcnow()
        for poll in self.polls:
            if not poll.closes_at:
                poll.close()

    @property
    def furthest_slide(self) -> int:
        """The furthest slide the class has reached."""
        return max(self.max_slide, self.slide)

    @property
    def screen_slide(self) -> int | None:
        return self.slide if self.slide_count else None

    # ---- Attendance: open, counted, approved, or restarted ----
    @property
    def check_in_open(self) -> bool:
        return self.is_active and self.attendance_open and self.approved_at is None

    def require_unapproved(self):
        if self.approved_at:
            refuse(409, "APPROVED", "Attendance is already approved. Restart attendance to change it")

    def open_check_in(self):
        self.require_live()
        self.require_unapproved()
        self.headcount = None  # more students may come in now, so the old number compares nothing
        self.attendance_open = True

    def close_check_in(self):
        self.require_live()
        self.attendance_open = False

    def count_people(self, people: int):
        self.require_live()
        self.require_unapproved()
        self.headcount = people
        self.attendance_open = False  # late scans must not change what was just counted

    def approve_attendance(self, check, class_list, allow_mismatch: bool):
        """check compares the check-ins with the headcount (room_check.py). An existing approval is kept as it is."""
        if self.approved_at:
            return
        if check.uncounted and not allow_mismatch:
            refuse(409, "NO_HEADCOUNT", "Type how many students are in the room before approving")
        if check.too_many and not allow_mismatch:
            refuse(409, "MORE_CHECKINS", check.message)
        self.attendance_open, self.photo_token = False, None
        self.approved_at = utcnow()
        self.approved_with_discrepancy = check.uncounted or check.too_many
        self.class_list = class_list

    def restart_attendance(self):
        """A new round. The caller deletes the check-ins of the old one."""
        self.require_live()
        self.photo_counts = self.photo_counted_at = self.headcount = self.approved_at = None
        self.approved_with_discrepancy = False
        self.class_list = None
        self.attendance_open = True
        self.attendance_round += 1

    # ---- One thing at a time in class ----
    @property
    def plan(self) -> list:
        return sorted(self.parts, key=lambda part: (part.position, part.id))

    @property
    def current_part(self):
        return next((part for part in self.parts if part.status == "current"), None)

    def require_no_vote(self, alone: bool):
        """A concept question (planned, a slide check or asked freely) has the attention of the class alone.

        Two ordinary polls may be open together. The caller holds the write lock, so two windows cannot both pass."""
        if self.is_active and any(poll.is_open and (alone or poll.is_concept) for poll in self.polls):
            refuse(409, "POLL_OPEN", "A vote is already open. Close it first")

    def require_no_slide_check(self):
        """A slide check runs until its second vote. Going on would close it, show the answer and lose that vote."""
        if any(poll.slide_check and poll.is_open for poll in self.polls):
            refuse(409, "CHECK_OPEN", "Finish the slide check first")


class AttendanceRecord(Base):
    __tablename__ = "attendance_records"
    __table_args__ = (UniqueConstraint("session_id", "student_email"),)
    id = Column(Integer, primary_key=True)
    session_id = Column(Integer, ForeignKey("sessions.id"), nullable=False)
    student_email = Column(String(254), nullable=False)
    student_name = Column(String(100), nullable=False)
    timestamp = Column(DateTime, nullable=False, default=utcnow)

    session = relationship("Session", back_populates="attendance_records")


class ClassList(Base):
    """Who was in the course when the lecturer approved the attendance. A table of its own, so older databases still open.

    Later joiners were not absent and later leavers were in class, so a report never reads the changing enrollment.
    A lecture that was approved before this table existed has no row, and its report says so."""
    __tablename__ = "class_lists"
    session_id = Column(Integer, ForeignKey("sessions.id"), primary_key=True)
    people = Column(JSON, nullable=False)         # [[email, name], ...]
    saved_at = Column(DateTime, nullable=False, default=utcnow)

    session = relationship("Session", back_populates="class_list")


class AttendanceException(Base):
    """A student who could not scan the QR: on the call from home, arrived late, or without a working phone.

    Never an AttendanceRecord, because a check-in means "scanned the code in the room". The lecturer decides on each one."""
    __tablename__ = "attendance_exceptions"
    __table_args__ = (UniqueConstraint("session_id", "student_email"), {"sqlite_autoincrement": True})
    id = Column(Integer, primary_key=True)
    session_id = Column(Integer, ForeignKey("sessions.id"), nullable=False)
    student_email = Column(String(254), nullable=False)
    student_name = Column(String(100), nullable=False)
    kind = Column(String(10), nullable=False)     # "home" (asked by the student), "late" or "no_phone" (by the lecturer)
    status = Column(String(10), nullable=False, default="waiting")  # waiting, accepted or declined
    created_at = Column(DateTime, nullable=False, default=utcnow)
    decided_at = Column(DateTime)

    session = relationship("Session", back_populates="exceptions")


class SlidePulse(Base):
    """The most students who were lost at the same time on a slide. One number: no names and no times.

    Peaks below 3 are never stored, so one or two people do not leave a trace."""
    __tablename__ = "slide_pulses"
    __table_args__ = (UniqueConstraint("session_id", "slide"),)
    id = Column(Integer, primary_key=True)
    session_id = Column(Integer, ForeignKey("sessions.id"), nullable=False)
    slide = Column(Integer, nullable=False)
    peak = Column(Integer, nullable=False)

    session = relationship("Session", back_populates="slide_pulses")
