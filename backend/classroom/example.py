"""A finished example, so a visitor does not meet an empty course. All of it is invented.

The demo and the public test course start with it: two finished lectures with slides, attendance, questions, polls and a
summary, slides that students marked as not clear, four practice questions (one of each kind) and a course page.
The texts, in English and in Hebrew, are in core/example_texts.py. The public test course is in Hebrew.
"""
from datetime import timedelta

from backend.classroom import media
from backend.core import models
from backend.core.example_texts import EN, HARD_SLIDE, HE

PUBLIC = HE  # what the public test course keeps


def lectures(db, course_id: str, words=EN) -> list[models.Session]:
    return db.query(models.Session).filter(
        models.Session.course_id == course_id, models.Session.title.in_(words.titles)).order_by(models.Session.id).all()


def add(db, course_id: str, words=EN) -> list[int]:
    """Adds the two lectures when neither exists. Returns the lectures that need slides."""
    if lectures(db, course_id, words):
        return []
    everyone = (db.query(models.User).join(models.StudentCourse, models.StudentCourse.student_email == models.User.email)
                .filter(models.StudentCourse.course_id == course_id).order_by(models.User.id).all())
    students = everyone[:3]  # those who came to class
    first, second = (finished_lecture(db, course_id, title, days, students, everyone) for title, days in zip(words.titles, (7, 2)))
    first.ai_summary = words.summary
    for number, student in enumerate(students):
        db.add(models.SlideFlag(session_id=first.id, student_email=student.email, slide=HARD_SLIDE, note=(*words.hard_notes, "")[number]))
    db.add(models.SlideFlag(session_id=first.id, student_email=students[0].email, slide=2, note=words.other_note))
    db.add(models.SlideFlag(session_id=second.id, student_email=students[-1].email, slide=HARD_SLIDE))
    db.add(models.ForumPost(session_id=first.id, student_email=students[0].email, student_name=students[0].name,
                            message=words.open_question, slide=HARD_SLIDE, created_at=first.started_at))
    question(db, first, students, words.first_poll, words.first_options, [(0, 1, 1)], slide=2)
    question(db, second, students, words.second_poll, words.second_options, [(0, 0, 1), (1, 1, 1)], slide=HARD_SLIDE)
    asker, teacher = students[1 % len(students)], db.query(models.User).join(models.Course, models.Course.lecturer_email == models.User.email).filter(
        models.Course.course_id == course_id).one()
    db.add(models.ForumPost(session_id=second.id, student_email=asker.email, student_name=asker.name, message=words.answered, slide=HARD_SLIDE,
                            asker_status="got_it", created_at=second.started_at, replies=[models.ForumReply(
                                author_email=teacher.email, author_name=teacher.name, created_at=second.ended_at + timedelta(days=1),
                                message=words.answer)]))
    return [first.id, second.id]


def add_course_parts(db, course_id: str, words=EN):
    """The practice questions and the course page, each only when the course has none."""
    course = db.query(models.Course).filter_by(course_id=course_id).one()
    if not course.practice_questions:
        first = next(iter(lectures(db, course_id, words)), None)
        for kind, slide, text, options, correct, solution in reversed(words.practice):  # the page shows the newest first
            db.add(models.PracticeQuestion(course_id=course_id, kind=kind, question=text, options=options, correct_option=correct,
                                           solution=solution, source=words.titles[0], session_id=first and first.id,
                                           slide=first and slide, by_ai=False))
            db.flush()
    if not course.page:
        kinds = ("text", "schedule", "grades", "list")
        course.page = models.CoursePage(published=True, by_ai=False, sections=[
            {"title": title, "kind": kind, "items": [{"name": name, "detail": detail} for name, detail in items]}
            for kind, (title, items) in zip(kinds, words.page)])


def finished_lecture(db, course_id, title, days_ago, students, everyone) -> models.Session:
    start = models.utcnow() - timedelta(days=days_ago)
    end = start + timedelta(minutes=90)
    lecture = models.Session(course_id=course_id, title=title, started_at=start, ended_at=end, is_active=False,
                             attendance_open=False, headcount=len(students), approved_at=start + timedelta(minutes=10))
    db.add(lecture)
    db.flush()
    db.add_all(models.AttendanceRecord(session_id=lecture.id, student_email=student.email, student_name=student.name,
                                       timestamp=start + timedelta(minutes=1)) for student in students)
    lecture.class_list = models.ClassList(people=[[person.email, person.name] for person in everyone],
                                          saved_at=lecture.approved_at)
    return lecture


def question(db, lecture, students, text, options, rounds, slide):
    """A closed concept question. Each round holds the choice of every student, and option 1 is correct."""
    poll = models.Poll(session_id=lecture.id, question=text, options=options, is_concept=True, correct_option=1,
                       is_active=False, round=len(rounds), slide=slide)
    db.add(poll)
    db.flush()
    db.add_all(models.PollVote(poll_id=poll.id, round=number, student_email=student.email, option=option)
               for number, choices in enumerate(rounds, 1) for student, option in zip(students, choices))


def clean(db, course_id: str, words=EN):
    """What visitors of the public site wrote in the example goes away. The newest text of the example itself
    is an answer from one day after its lecture."""
    for lecture in lectures(db, course_id, words):
        after = lecture.ended_at + timedelta(days=1)
        for post in lecture.forum_posts:
            if post.created_at > after:
                db.delete(post)
            for reply in post.replies:
                if reply.created_at > after:
                    db.delete(reply)
        for poll in lecture.polls:
            if poll.closes_at:  # opened after the lecture
                db.delete(poll)
            for comment in poll.comments:
                db.delete(comment)
        lecture.ai_summary = words.summary if lecture.title == words.titles[0] else None
    for row in db.query(models.PracticeAnswer).join(models.PracticeQuestion).filter(models.PracticeQuestion.course_id == course_id):
        db.delete(row)
    db.flush()


def replace_older(session_factory, course_id: str):
    """The public test course once kept this example in English. That invented copy goes away, and nothing else."""
    with session_factory.begin() as db:
        old = lectures(db, course_id, EN)
        ids = [lecture.id for lecture in old if not lecture.is_active]
        for lecture in old:
            if lecture.id in ids:
                db.delete(lecture)
    for lecture_id in ids:
        media.remove(lecture_id)


def add_slides(db, lecture_ids: list[int], words=EN):
    """After the commit, because drawing the slides takes a moment."""
    for lecture_id in lecture_ids:
        lecture = db.get(models.Session, lecture_id)
        lecture.slide_count = media.save_deck(lecture_id, words.slides.name, words.slides.read_bytes())
        lecture.slide = lecture.max_slide = lecture.slide_count
        db.commit()


def prepare(session_factory, course_id: str, words=EN):
    """Once at the start of a demo or a public test site."""
    with session_factory.begin() as db:
        new = add(db, course_id, words)
        add_course_parts(db, course_id, words)
    with session_factory() as db:
        add_slides(db, new, words)
