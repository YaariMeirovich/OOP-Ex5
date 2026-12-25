"""The public test accounts do everything that a real account does. Only the way in is different: no code is needed.

Anybody on the internet can open them, so there is a high limit on the amounts: files, AI calls, courses and texts.
"""
import shutil

from backend.accounts import limits
from backend.core import invites, models
from backend.core.database import DATA_DIR
from backend.core.rules import require

NO_AI_LEFT = "The test accounts used all their AI for today. Try again tomorrow"
AI_CALLS_PER_DAY, VIDEOS_PER_DAY = 150, 5  # for all test accounts together, because Google may charge for them
UPLOADS_PER_ADDRESS, UPLOADS_PER_DAY = 100, 1000  # in an hour from one address, and in a day of all visitors
FREE_SPACE = 100 * 1024 * 1024  # that uploads leave on the disk
COURSES_PER_ADDRESS = 30  # in an hour
LIMITS = {models.Course: 100, models.Session: 200, models.Assignment: 100, models.Poll: 100,
          models.LectureDraft: 50, models.DraftPoll: 50,
          models.ForumPost: 1000, models.ForumReply: 200, models.PollComment: 500}


def check_upload(address: str):
    """Before a visitor sends a file. The sizes are those of a real account."""
    require(not (limits.count_and_check("uploads", address, UPLOADS_PER_ADDRESS, 3600)
                 or limits.count_and_check("uploads", "", UPLOADS_PER_DAY, 86400)), 429,
            "You sent many files in a short time. Try again later")
    require(shutil.disk_usage(DATA_DIR).free > FREE_SPACE, 429, "The test site has no room for more files now")


def may_ask_ai(email: str, count: bool = False) -> bool:
    """May this person use Gemini now? Test accounts share a small number of calls for each day."""
    if not invites.is_test(email):
        return True
    ask = limits.count_and_check if count else limits.is_over
    return not ask("ai of test accounts", "all", AI_CALLS_PER_DAY, 86400)


def take_ai_call(email: str, video: bool = False):
    if video and invites.is_test(email):
        require(not limits.count_and_check("videos of test accounts", "all", VIDEOS_PER_DAY, 86400), 429, NO_AI_LEFT)
    require(may_ask_ai(email, count=True), 429, NO_AI_LEFT)


def check_new_course(db, user, address: str):
    if invites.is_open(user.email):
        require(not limits.count_and_check("courses", address, COURSES_PER_ADDRESS, 3600), 429,
                "You created many courses in a short time. Try again in an hour")
        check_room(db, user, models.Course, lecturer_email=user.email)


def check_room(db, user, table, **where):
    """The most rows of one kind that the public accounts can have in one place."""
    require(not invites.is_open(user.email) or db.query(table).filter_by(**where).count() < LIMITS[table], 429,
            "There is no room for more. Delete something to continue")
