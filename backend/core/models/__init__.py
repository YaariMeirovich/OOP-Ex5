"""Database tables, one file for each subject. Each table also holds the rules of its own state.

Other modules write models.Poll, whatever file it is in. Children are removed with their parent through ORM cascades."""
from backend.core.models.base import Base, utcnow
from backend.core.models.accounts import User, Member, LoginChallenge, MailCount, LoginSession
from backend.core.models.class_plan import ClassPart, PartTopic, PartSignal
from backend.core.models.courses import Course, StudentCourse, JoinRequest, Notification
from backend.core.models.homework import Assignment, Submission
from backend.core.models.learning import (
    Prep, PrepResponse, Note, LectureVisit, PracticeAttempt, SlideLook, SlideRequest, QuestionRetry, PlanItem)
from backend.core.models.lectures import Session, AttendanceRecord, ClassList, AttendanceException, SlidePulse
from backend.core.models.polls import Poll, SlideCheck, PollVote, PollComment
from backend.core.models.questions import ForumPost, ForumReply, QuestionSupport, Promise, PromiseWait

__all__ = ["Base", "utcnow",
           "User", "Member", "LoginChallenge", "MailCount", "LoginSession",
           "ClassPart", "PartTopic", "PartSignal",
           "Course", "StudentCourse", "JoinRequest", "Notification",
           "Assignment", "Submission",
           "Prep", "PrepResponse", "Note", "LectureVisit", "PracticeAttempt", "SlideLook", "SlideRequest", "QuestionRetry", "PlanItem",
           "Session", "AttendanceRecord", "ClassList", "AttendanceException", "SlidePulse",
           "Poll", "SlideCheck", "PollVote", "PollComment",
           "ForumPost", "ForumReply", "QuestionSupport", "Promise", "PromiseWait"]
