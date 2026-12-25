"""Database tables. Children are removed with their parent through ORM cascades."""
from datetime import datetime, timezone

from sqlalchemy import (JSON, Boolean, Column, DateTime, ForeignKey, Integer, LargeBinary, String, Text,
                        UniqueConstraint)
from sqlalchemy.orm import relationship

from backend.core.database import Base


def utcnow() -> datetime:
    """Naive UTC, the format SQLite stores."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def children(name, parent):
    return relationship(name, back_populates=parent, cascade="all, delete-orphan")


# ---- Accounts ----
class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    email = Column(String(254), unique=True, nullable=False)
    name = Column(String(100), nullable=False)
    role = Column(String(10), nullable=False)  # "lecturer" or "student"


class Member(Base):
    """A person managed by institution/*.csv. Not active: removed from the files, so no sign-in, but all history stays."""
    __tablename__ = "members"
    email = Column(String(254), primary_key=True)
    role = Column(String(10), nullable=False)
    active = Column(Boolean, nullable=False, default=True)
    changed_at = Column(DateTime, nullable=False, default=utcnow)


class LoginChallenge(Base):
    """The latest one-time code of an email. Only an HMAC of the code is stored."""
    __tablename__ = "login_challenges"
    email = Column(String(254), primary_key=True)
    digest = Column(LargeBinary, nullable=False)
    issued = Column(Integer, nullable=False)
    attempts = Column(Integer, nullable=False, default=0)


class MailCount(Base):
    """Sign-in emails of one day (UTC). Stored, so a restart does not reset the daily limit."""
    __tablename__ = "mail_counts"
    day = Column(Integer, primary_key=True)
    sent = Column(Integer, nullable=False, default=0)
    to_new = Column(Integer, nullable=False, default=0)  # to new addresses and to students who signed up alone


class LoginSession(Base):
    """Lets the server end a JWT before it expires (sign-out)."""
    __tablename__ = "login_sessions"
    id = Column(String(64), primary_key=True)
    email = Column(String(254), nullable=False, index=True)
    expires = Column(Integer, nullable=False)


# ---- Courses and lectures ----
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


# ---- Questions and polls ----
class ForumPost(Base):
    __tablename__ = "forum_posts"
    __table_args__ = {"sqlite_autoincrement": True}  # plan topics remember this number, so it is never reused
    id = Column(Integer, primary_key=True)
    session_id = Column(Integer, ForeignKey("sessions.id"), nullable=False, index=True)
    student_email = Column(String(254), nullable=False)
    student_name = Column(String(100), nullable=False)
    message = Column(Text, nullable=False)
    slide = Column(Integer)                       # slide the question is about, None = general
    asker_status = Column(String(10))             # None = not confirmed, "got_it" or "unclear"
    created_at = Column(DateTime, nullable=False, default=utcnow)

    session = relationship("Session", back_populates="forum_posts")
    replies = children("ForumReply", "post")
    supports = children("QuestionSupport", "post")
    promise = relationship("Promise", back_populates="post", uselist=False, cascade="all, delete-orphan")


class ForumReply(Base):
    __tablename__ = "forum_replies"
    id = Column(Integer, primary_key=True)
    post_id = Column(Integer, ForeignKey("forum_posts.id"), nullable=False, index=True)
    author_email = Column(String(254), nullable=False)
    author_name = Column(String(100), nullable=False)
    message = Column(Text, nullable=False)
    created_at = Column(DateTime, nullable=False, default=utcnow)

    post = relationship("ForumPost", back_populates="replies")


class QuestionSupport(Base):
    """"Me too" on a question. The email only prevents double counting; the app shows a number, never who."""
    __tablename__ = "question_supports"
    __table_args__ = (UniqueConstraint("post_id", "student_email"),)
    id = Column(Integer, primary_key=True)
    post_id = Column(Integer, ForeignKey("forum_posts.id"), nullable=False)
    student_email = Column(String(254), nullable=False)

    post = relationship("ForumPost", back_populates="supports")


class Promise(Base):
    """"I'll check and get back to you": an answer the lecturer still owes the class, about a question or said aloud.

    It is closed only with words that everybody can read, also when the lecturer cannot answer."""
    __tablename__ = "promises"
    __table_args__ = {"sqlite_autoincrement": True}
    id = Column(Integer, primary_key=True)
    course_id = Column(String(40), ForeignKey("courses.course_id"), nullable=False, index=True)
    session_id = Column(Integer, ForeignKey("sessions.id", ondelete="SET NULL"))  # the lecture where it was promised
    post_id = Column(Integer, ForeignKey("forum_posts.id", ondelete="CASCADE"), unique=True)  # None = said aloud
    text = Column(String(300))                    # only for a promise that was said aloud
    status = Column(String(10), nullable=False, default="open")  # open, answered or cannot
    answer = Column(Text)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    closed_at = Column(DateTime)

    course = relationship("Course", back_populates="promises")
    post = relationship("ForumPost", back_populates="promise")
    waits = children("PromiseWait", "promise")


class PromiseWait(Base):
    """"I'm waiting too" on a promise that was said aloud. On a question the same tap is "Me too"."""
    __tablename__ = "promise_waits"
    __table_args__ = (UniqueConstraint("promise_id", "student_email"),)
    id = Column(Integer, primary_key=True)
    promise_id = Column(Integer, ForeignKey("promises.id"), nullable=False)
    student_email = Column(String(254), nullable=False)

    promise = relationship("Promise", back_populates="waits")


class Poll(Base):
    __tablename__ = "polls"
    __table_args__ = {"sqlite_autoincrement": True}  # plan topics remember this number, so it is never reused
    id = Column(Integer, primary_key=True)
    session_id = Column(Integer, ForeignKey("sessions.id"), nullable=False, index=True)
    question = Column(String(300), nullable=False)
    options = Column(JSON, nullable=False)
    allow_multiple = Column(Boolean, nullable=False, default=False)
    is_active = Column(Boolean, nullable=False, default=True)
    closes_at = Column(DateTime)                  # only for polls opened after the lecture
    # Vote, discuss, revote. Results stay hidden from students until the poll closes.
    is_concept = Column(Boolean, nullable=False, default=False)
    correct_option = Column(Integer)              # index in options, revealed only after closing
    round = Column(Integer, nullable=False, default=1)
    slide = Column(Integer)                       # slide on screen when the poll was opened
    # Practice after class: only a closed concept question that the lecturer approved.
    in_practice = Column(Boolean, nullable=False, default=False)
    explanation = Column(Text)
    # Set when the question checks a topic from the plan, so the next result can be shown beside the old one.
    plan_item_id = Column(Integer, ForeignKey("plan_items.id", ondelete="SET NULL"))

    session = relationship("Session", back_populates="polls")
    practice_attempts = children("PracticeAttempt", "poll")
    retries = children("QuestionRetry", "poll")
    votes = children("PollVote", "poll")
    comments = children("PollComment", "poll")
    slide_check = relationship("SlideCheck", back_populates="poll", uselist=False, cascade="all, delete-orphan")

    def votes_in(self, number: int) -> list["PollVote"]:
        """The votes of the first or of the second round."""
        return [vote for vote in self.votes if vote.round == number]

    def before_and_after(self) -> list[tuple[bool, bool]]:
        """Was the answer right, before and after the discussion? One pair for each student who voted twice, without a name."""
        first, second = ({vote.student_email: vote.option == self.correct_option for vote in self.votes_in(number)}
                         for number in (1, 2))
        return [(first[email], second[email]) for email in first.keys() & second.keys()]


class SlideCheck(Base):
    """A question the lecturer asked because students were lost on a slide. A table of its own, so older databases still open.

    The slide is Poll.slide. Only numbers are kept about the lost students: never who they were."""
    __tablename__ = "slide_checks"
    poll_id = Column(Integer, ForeignKey("polls.id"), primary_key=True)
    lost = Column(Integer)                        # lost when the question was asked; None = fewer than 3 by then
    explained_at = Column(DateTime)               # the first vote closed, and the lecturer explains before the second one
    decision = Column(String(10))                 # None = not decided, "clear" or "next"
    decided_at = Column(DateTime)

    poll = relationship("Poll", back_populates="slide_check")


class PollVote(Base):
    __tablename__ = "poll_votes"
    __table_args__ = (UniqueConstraint("poll_id", "round", "student_email", "option"),)
    id = Column(Integer, primary_key=True)
    poll_id = Column(Integer, ForeignKey("polls.id"), nullable=False)
    round = Column(Integer, nullable=False, default=1)
    student_email = Column(String(254), nullable=False)
    option = Column(Integer, nullable=False)      # index in Poll.options

    poll = relationship("Poll", back_populates="votes")


class PollComment(Base):
    __tablename__ = "poll_comments"
    id = Column(Integer, primary_key=True)
    poll_id = Column(Integer, ForeignKey("polls.id"), nullable=False, index=True)
    email = Column(String(254), nullable=False)
    author_name = Column(String(100), nullable=False)
    message = Column(Text, nullable=False)
    created_at = Column(DateTime, nullable=False, default=utcnow)

    poll = relationship("Poll", back_populates="comments")


# ---- The learning loop: prepare, note, practise, plan the next class ----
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


# ---- The class plan that runs the lecture ----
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

    def end(self):
        self.status, self.ended_at, self.clock_ends = "done", utcnow(), None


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


# ---- Homework ----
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
