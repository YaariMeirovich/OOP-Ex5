"""Database tables, one file for each subject. Each table also holds the rules of its own state.

Other modules write models.Poll, whatever file it is in. Children are removed with their parent through ORM cascades."""
from backend.core.models.base import Base, utcnow
from backend.core.models.accounts import User, Member, LoginChallenge, MailCount, LoginSession
from backend.core.models.courses import (Course, StudentCourse, TrialCourse, TrialStudent, JoinRequest,
                                         CourseInvite, CourseLink, Notification)
from backend.core.models.drafts import LectureDraft, DraftPoll
from backend.core.models.homework import Assignment, Submission, HeldGrade, SetAsideWork, EmailUpdate, EmailOptOut
from backend.core.models.institutions import Institution, ManagedAccount, AdminSession, AdminAction
from backend.core.models.learning import SlideFlag, UnderstoodSlide, UnclearReport, CoursePage
from backend.core.models.lectures import Session, AttendanceRecord, ClassList, Transcript, AttendanceException
from backend.core.models.polls import Poll, PollVote, PollComment
from backend.core.models.practice import (PracticeQuestion, ChoiceQuestion, CodeQuestion, TextQuestion, MathQuestion,
                                          PracticeAnswer, PracticeHint, TutorMessage)
from backend.core.models.questions import ForumPost, ForumReply, QuestionSupport

__all__ = ["Base", "utcnow",
           "User", "Member", "LoginChallenge", "MailCount", "LoginSession",
           "Institution", "ManagedAccount", "AdminSession", "AdminAction",
           "Course", "StudentCourse", "TrialCourse", "TrialStudent", "JoinRequest", "CourseInvite", "CourseLink", "Notification",
           "LectureDraft", "DraftPoll",
           "Assignment", "Submission", "HeldGrade", "SetAsideWork", "EmailUpdate", "EmailOptOut",
           "SlideFlag", "UnderstoodSlide", "UnclearReport", "CoursePage",
           "PracticeQuestion", "ChoiceQuestion", "CodeQuestion", "TextQuestion", "MathQuestion",
           "PracticeAnswer", "PracticeHint", "TutorMessage",
           "Session", "AttendanceRecord", "ClassList", "Transcript", "AttendanceException",
           "Poll", "PollVote", "PollComment",
           "ForumPost", "ForumReply", "QuestionSupport"]
