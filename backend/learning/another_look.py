"""Worth another look: after class a student finds the slides that were not clear, and does something about each.

The reasons are votes, bookmarks and practice that the database already has, so lectures from before this list appear too.
"I'm lost" is not a reason here: the server never learns which student pressed it. The phone keeps that mark and adds it
to the list by itself (frontend/js/another-look.js). Everything here is private: no route shows it, or a total of it,
to the lecturer. The one exception is what the student sends on purpose: "Ask to go over it in class". The plan of the
lecturer counts these requests from 3 up (evidence.add_requests), and why the student asked is never saved.
"""
from collections import defaultdict
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from backend.accounts import auth
from backend.classroom import media
from backend.classroom.discussion import find_poll, poll_open, short_hash
from backend.classroom.topic_visibility import shown_places
from backend.classroom.topics import covered_places
from backend.core import models
from backend.core.common import (lecture_for_member, lecture_title, member_course, refuse, require, require_student,
                                 write_lock)
from backend.learning.study import answer_view, PracticeAnswer

router = APIRouter(prefix="/api", tags=["another look"])
NAMED_LECTURES = 15  # the names of slides are read from files, so only the newest lectures get them
NAME_LENGTH = 90


class Decision(BaseModel):
    action: Literal["clear", "keep", "undo"]
    version: str  # what the student saw, so a tab that is out of date changes nothing


# ---- Why a slide is in the list ----
def questions_of(db, session_ids) -> list[models.Poll]:
    """The questions of finished lectures that can be tried again: the vote is closed and the right answer is known."""
    rows = db.query(models.Poll).filter(
        models.Poll.session_id.in_(session_ids), models.Poll.is_concept,
        models.Poll.correct_option.is_not(None)).order_by(models.Poll.id)
    return [poll for poll in rows if not poll_open(poll)]


def reasons(db, polls: list[models.Poll], session_ids, email: str) -> dict[tuple[int, int], dict[str, str]]:
    """(lecture, slide) -> {key: kind}. Slide 0 is the lecture itself, for lectures without slides.

    A key changes when something new happens, so a slide that was marked as clear comes back only then."""
    ids, found = [poll.id for poll in polls], defaultdict(dict)
    votes = {vote.poll_id: vote.option for vote in db.query(models.PollVote).filter(
        models.PollVote.poll_id.in_(ids), models.PollVote.student_email == email).order_by(models.PollVote.round)}
    tried = {row.poll_id: row for row in db.query(models.PracticeAttempt).filter(
        models.PracticeAttempt.poll_id.in_(ids), models.PracticeAttempt.student_email == email)}
    for poll in polls:
        place = poll.session_id, poll.slide or 0
        if votes.get(poll.id, poll.correct_option) != poll.correct_option:  # the last vote: a corrected one is not here
            found[place][f"vote:{poll.id}"] = "vote"
        if poll.in_practice and poll.id in tried and not tried[poll.id].solved:
            found[place][f"practice:{poll.id}:{tried[poll.id].tries}"] = "practice"
    for note in db.query(models.Note).filter(models.Note.session_id.in_(session_ids), models.Note.bookmark,
                                             models.Note.student_email == email):
        found[note.session_id, note.slide]["bookmark"] = "bookmark"
    return found


def version_of(why: dict[str, str], look: models.SlideLook | None) -> str:
    return short_hash([sorted(why), look.version if look else 0])


def asked_again(why: dict[str, str], polls: list[models.Poll]) -> list[int]:
    """The questions of one slide: those the student missed, otherwise the last one that was asked there."""
    missed = {int(key.split(":")[1]) for key in why if ":" in key}
    return sorted(missed) or [poll.id for poll in polls][-1:]


# ---- The list ----
@router.get("/courses/{course_id}/another-look")
def another_look(course_id: str, user: auth.CurrentUser, db: auth.Db):
    """My slides of the finished lectures, newest lecture first.

    The questions and the names of all slides are sent, not only of those in the list. The phone needs them for the
    slides it remembers by itself, and the server must not learn which these are."""
    member_course(db, course_id, user)
    require_student(user)
    everything = db.query(models.Session).filter_by(course_id=course_id).order_by(models.Session.id.desc()).all()
    lectures = [lecture for lecture in everything if not lecture.is_active]
    ids = [lecture.id for lecture in lectures]
    polls = questions_of(db, ids)
    why = reasons(db, polls, ids, user.email)
    looks = {(row.session_id, row.slide): row for row in db.query(models.SlideLook).filter(
        models.SlideLook.session_id.in_(ids), models.SlideLook.student_email == user.email)}
    tries = {table: {row.poll_id: row for row in db.query(table).filter(
        table.poll_id.in_([poll.id for poll in polls]), table.student_email == user.email)}
        for table in (models.PracticeAttempt, models.QuestionRetry)}
    planned, covered, answered = shown_places(db, course_id)
    # A request stays in the list until it is taken back or the class went back to the slide.
    mine = {(row.session_id, row.slide): row.created_at for row in db.query(models.SlideRequest).filter(
        models.SlideRequest.session_id.in_(ids), models.SlideRequest.student_email == user.email)}
    requests = {place for place, at in mine.items() if place not in answered or at > answered[place]}
    covered = {*covered, *(mine.keys() - requests)}
    asked, listed = defaultdict(list), defaultdict(list)
    for poll in polls:
        asked[poll.session_id].append(poll)
    for (session_id, slide), keys in sorted(why.items()):
        look = looks.get((session_id, slide))
        fresh = {key: kind for key, kind in keys.items() if not look or key not in look.cleared}
        if fresh:
            here = [poll for poll in asked[session_id] if (poll.slide or 0) == slide]
            listed[session_id].append({"slide": slide, "reasons": sorted(set(fresh.values())),
                                       "questions": asked_again(fresh, here), "version": version_of(keys, look)})
    return {"had_items": bool(why or requests), "live": [lecture.id for lecture in everything if lecture.is_active],
            "lectures": [{"session_id": lecture.id, "title": lecture_title(lecture), "slide_count": lecture.slide_count,
                          "names": names(lecture) if index < NAMED_LECTURES else [], "items": listed[lecture.id],
                          # For all slides, because the phone adds slides of its own.
                          "requests": slides_in(requests, lecture), "planned": slides_in(planned, lecture),
                          "covered": slides_in(covered, lecture),
                          # I asked, and the class went back to it. "Is it clear now?" waits for my answer.
                          "returned": slides_in(mine.keys() - requests, lecture),
                          "questions": [question_view(poll, tries) for poll in asked[lecture.id]]}
                         for index, lecture in enumerate(lectures)]}


def slides_in(places, lecture: models.Session) -> list[int]:
    return sorted(slide for session_id, slide in places if session_id == lecture.id)


def names(lecture: models.Session) -> list[str]:
    if not lecture.slide_count:
        return []
    texts = [" ".join(text.split()) for text in media.slide_names(lecture.id)]
    return [text if len(text) <= NAME_LENGTH else text[:NAME_LENGTH].rstrip() + "…" for text in texts]


def question_view(poll: models.Poll, tries: dict) -> dict:
    mine = tries[models.PracticeAttempt if poll.in_practice else models.QuestionRetry].get(poll.id)
    # The vote is closed, so the class already saw the right option ("known"). With it the phone checks an answer by itself
    # on a slide that only the phone knows: a request would tell the server that this student had pressed "I'm lost".
    known = {} if poll.in_practice else {"known": poll.correct_option}
    return {"poll_id": poll.id, "slide": poll.slide or 0, "question": poll.question, "options": poll.options,
            "practice": poll.in_practice, **known, **answer_view(poll, mine)}


# ---- What the student decides ----
def finished_slide(db, session_id: int, slide: int, user) -> models.Session:
    lecture = lecture_for_member(db, session_id, user)
    require_student(user)
    require(0 <= slide <= lecture.slide_count, 404, "This lecture has no such slide")
    if lecture.is_active:
        refuse(409, "NOT_ENDED", "The lecture is still running")
    return lecture


def my_request(db, session_id: int, slide: int, user):
    return db.query(models.SlideRequest).filter_by(session_id=session_id, slide=slide, student_email=user.email)


@router.put("/sessions/{session_id}/another-look/{slide}/ask")
def ask_in_class(session_id: int, slide: int, user: auth.CurrentUser, db: auth.Db):
    """Any slide of a finished lecture. The server cannot check the reason, because it may be known only to the phone."""
    with write_lock(db):
        lecture = finished_slide(db, session_id, slide, user)
        mine = my_request(db, session_id, slide, user).first()
        if not mine:
            db.add(models.SlideRequest(session_id=session_id, slide=slide, student_email=user.email))
        else:  # the class went back to it after the first request, so this is a new one. Nobody is told that.
            items = db.query(models.PlanItem).filter_by(course_id=lecture.course_id, done=True).all()
            if covered_places(items).get((session_id, slide), mine.created_at) > mine.created_at:
                mine.created_at = models.utcnow()
    return {"asked": True}


@router.delete("/sessions/{session_id}/another-look/{slide}/ask")
def take_back(session_id: int, slide: int, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        finished_slide(db, session_id, slide, user)
        my_request(db, session_id, slide, user).delete()
    return {"asked": False}


@router.put("/sessions/{session_id}/another-look/{slide}")
def decide(session_id: int, slide: int, body: Decision, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        finished_slide(db, session_id, slide, user)
        why = reasons(db, questions_of(db, [session_id]), [session_id], user.email)[session_id, slide]
        look = db.query(models.SlideLook).filter_by(session_id=session_id, student_email=user.email, slide=slide).first()
        if not why or body.version != version_of(why, look):
            refuse(409, "LIST_CHANGED", "This slide changed meanwhile. The list is up to date now")
        if not look:
            look = models.SlideLook(session_id=session_id, student_email=user.email, slide=slide, version=0,
                                    cleared=[], before=[])
            db.add(look)
        look.version += 1
        if body.action == "clear":
            look.before, look.cleared = look.cleared, sorted(why)
            my_request(db, session_id, slide, user).delete()  # Undo does not send it again: only the student asks
        elif body.action == "undo":
            look.cleared = look.before
        else:
            look.before = look.cleared  # "Not yet": there is nothing to undo any more
        db.flush()
        return {"version": version_of(why, look), "cleared": not set(why) - set(look.cleared)}


# ---- The question again, alone ----
def retry_poll(db, poll_id: int, user: models.User) -> models.Poll:
    poll = find_poll(db, poll_id)
    lecture_for_member(db, poll.session_id, user)
    require_student(user)
    if poll.session.is_active or poll_open(poll):
        refuse(409, "NOT_ENDED", "The lecture is still running")
    if poll.in_practice:
        refuse(409, "IN_PRACTICE", "This question is in practice now")
    if not poll.is_concept or poll.correct_option is None:
        refuse(409, "NO_ANSWER", "This question has no marked answer")
    return poll


def my_retry(db, poll: models.Poll, user: models.User) -> models.QuestionRetry:
    """My earlier tries, or a new row.

    The new row is saved only when the server itself has a reason to list the slide. Otherwise the only reason is the
    "I'm lost" mark on the phone, and a saved try would tell that this student had pressed it."""
    mine = db.query(models.QuestionRetry).filter_by(poll_id=poll.id, student_email=user.email).first()
    if not mine:
        mine = models.QuestionRetry(poll_id=poll.id, student_email=user.email, tries=0, solved=False, revealed=False)
        if reasons(db, questions_of(db, [poll.session_id]), [poll.session_id], user.email)[poll.session_id, poll.slide or 0]:
            db.add(mine)
    return mine


@router.post("/retry/{poll_id}/answer")
def answer(poll_id: int, body: PracticeAnswer, user: auth.CurrentUser, db: auth.Db):
    """Never a practice attempt and never a vote, so no number that the lecturer sees can change."""
    with write_lock(db):
        poll = retry_poll(db, poll_id, user)
        require(0 <= body.option < len(poll.options), 400, "Invalid poll option")
        mine = my_retry(db, poll, user)
        if not mine.solved:  # after solving, more tries change nothing
            mine.tries += 1
            mine.last_option, mine.solved = body.option, body.option == poll.correct_option
        return {"correct": body.option == poll.correct_option, **answer_view(poll, mine)}


@router.post("/retry/{poll_id}/reveal")
def reveal(poll_id: int, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        poll = retry_poll(db, poll_id, user)
        mine = my_retry(db, poll, user)
        mine.revealed = True
        return answer_view(poll, mine)
