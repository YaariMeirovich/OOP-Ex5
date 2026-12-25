"""Polls, votes and comments."""
from sqlalchemy import JSON, Boolean, Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship

from backend.core.models.base import Base, children, utcnow
from backend.core.rules import MIN_GROUP, refuse, require


class Poll(Base):
    __tablename__ = "polls"
    __table_args__ = {"sqlite_autoincrement": True}  # an open screen must never vote in a newer poll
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
    in_practice = Column(Boolean, nullable=False, default=False)  # not used any more: databases of earlier versions need it

    session = relationship("Session", back_populates="polls")
    votes = children("PollVote", "poll")
    comments = children("PollComment", "poll")

    @property
    def is_open(self) -> bool:
        if self.closes_at:
            return self.is_active and utcnow() < self.closes_at
        return self.is_active and self.session.is_active

    def require_open(self):
        if not self.is_open:
            refuse(409, "POLL_CLOSED", "This poll is closed")

    def close(self):
        self.is_active = False

    def start_second_vote(self):
        """After the students discussed. The first vote is kept for the comparison."""
        require(self.is_concept, 400, "Only a concept question has a second round")
        self.require_open()
        require(self.round == 1, 409, "The second round already started")
        if not self.votes:
            refuse(409, "NO_VOTES", "Nobody has voted yet")
        self.round = 2

    def require_vote(self, option: int, round: int | None):
        """round is the one on the student's screen: a slow first vote must not count as the second one."""
        self.require_open()
        if round not in (None, self.round):
            refuse(409, "ROUND_CHANGED", "The second vote started. Vote again after the discussion")
        require(0 <= option < len(self.options), 400, "Invalid poll option")

    def after_press(self, chosen: set[int], option: int, wanted: bool | None) -> set[int]:
        """The options of one student after a press. A single choice is replaced. With several answers a press adds or
        removes one, and wanted says which of the two the screen showed."""
        if not self.allow_multiple:
            return {option}
        if wanted is None:
            return chosen ^ {option}
        return chosen | {option} if wanted else chosen - {option}

    def votes_in(self, number: int) -> list["PollVote"]:
        """The votes of the first or of the second round."""
        return [vote for vote in self.votes if vote.round == number]

    def before_and_after(self) -> list[tuple[bool, bool]]:
        """Was the answer right, before and after the discussion? One pair for each student who voted twice, without a name."""
        first, second = ({vote.student_email: vote.option == self.correct_option for vote in self.votes_in(number)}
                         for number in (1, 2))
        return [(first[email], second[email]) for email in first.keys() & second.keys()]

    @property
    def compared(self) -> list[tuple[bool, bool]]:
        """before_and_after() once both votes are over, and only from MIN_GROUP students. Empty: nothing to show."""
        if not self.is_concept or self.correct_option is None or self.round != 2 or self.is_open:
            return []
        pairs = self.before_and_after()
        return pairs if len(pairs) >= MIN_GROUP else []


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
