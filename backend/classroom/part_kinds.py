"""What each kind of class part does when it starts, runs and stops.

The plan (runner.py) asks the kind and never compares its name. The lecturer can change the kind of a part before it
starts, so the kind is an object beside the row, and not a subclass of the table."""
from datetime import timedelta

from backend.classroom import discussion
from backend.classroom.topics import checked_topic
from backend.core import models
from backend.core.rules import refuse


class PartKind:
    """A talk: only a line in the plan. The other kinds change what is different."""
    has_clock = False
    has_options = False
    takes_signals = False  # "done", "more time" and "stuck" on the phones

    def start(self, db, part, user):
        part.start()

    def require_can_stop(self, part):
        pass

    def stop(self, part):
        part.end()

    def extend(self, part):
        refuse(409, "NO_CLOCK", "This part is no longer running")

    def require_vote_allowed(self):
        """A vote never ends a task or a break by itself, or competes with it."""


class TimedPart(PartKind):
    """One instruction and one clock on every screen."""
    has_clock = True
    EXTRA = timedelta(minutes=2)

    def start(self, db, part, user):
        super().start(db, part, user)
        part.clock_ends = part.started_at + timedelta(minutes=part.minutes)

    def extend(self, part):
        """Counted from now when the time was already up. Whoever asked for more time got an answer."""
        part.clock_ends = max(part.clock_ends, models.utcnow()) + self.EXTRA
        for row in [row for row in part.signals if row.state == "more"]:
            part.signals.remove(row)


class Task(TimedPart):
    takes_signals = True

    def require_vote_allowed(self):
        refuse(409, "TASK_RUNNING", "A task is running. End it before you open a vote")


class Break(TimedPart):
    def require_vote_allowed(self):
        refuse(409, "TASK_RUNNING", "A break is running. End it before you open a vote")


class Question(PartKind):
    """Opens a vote, and closes it when the class goes on."""
    has_options = True

    def start(self, db, part, user):
        super().start(db, part, user)
        part.poll_id = discussion.add_poll(db, part.session, user, discussion.NewPoll(  # refused when another vote is open
            question=part.title, options=part.options, is_concept=True, correct_option=part.correct_option,
            plan_item_id=checked_topic(db, part))).id

    def require_can_stop(self, part):
        part.session.require_no_slide_check()

    def stop(self, part):
        for poll in part.session.polls:
            if poll.id == part.poll_id:
                poll.close()
        super().stop(part)


KINDS = {"talk": PartKind(), "task": Task(), "question": Question(), "break": Break()}


def kind_of(part) -> PartKind:
    return KINDS[part.kind]
