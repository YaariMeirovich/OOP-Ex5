"""A finished example of the main idea: one hard topic, from the first lecture to the next one.

The demo and the public test course start with it, so a visitor does not meet an empty course. All of it is invented.
Lecture 1: three students are lost on slide 3. Lecture 2: they ask for help with it, vote twice, and it is covered.
A question from lecture 1 is still open, for the next class.
The texts, in English and in Hebrew, are in core/example_texts.py. The public test course is in English.
"""
from datetime import timedelta

from backend.classroom import media
from backend.core import models
from backend.core.example_texts import EN, HARD_SLIDE

TITLES, HARD_TOPIC, OPEN_QUESTION = EN.titles, EN.hard_topic, EN.open_question  # what the public test course keeps


def lectures(db, course_id: str, words=EN) -> list[models.Session]:
    return db.query(models.Session).filter(
        models.Session.course_id == course_id, models.Session.title.in_(words.titles)).order_by(models.Session.id).all()


def add(db, course_id: str, words=EN) -> list[int]:
    """Adds the two lectures and the plan when neither lecture exists. Returns the lectures that need slides."""
    if lectures(db, course_id, words):
        return []
    everyone = (db.query(models.User).join(models.StudentCourse, models.StudentCourse.student_email == models.User.email)
                .filter(models.StudentCourse.course_id == course_id).order_by(models.User.id).all())
    students = everyone[:3]  # those who came to class
    first, second = (finished_lecture(db, course_id, title, days, students, everyone) for title, days in zip(words.titles, (7, 2)))
    db.add(models.SlidePulse(session_id=first.id, slide=HARD_SLIDE, peak=len(students)))
    db.add(models.ForumPost(session_id=first.id, student_email=students[0].email, student_name=students[0].name,
                            message=words.open_question, slide=HARD_SLIDE, created_at=first.started_at))
    question(db, first, students, words.first_poll, words.first_options, [(0, 1, 1)],
             slide=2, in_practice=True, explanation=words.first_explanation)
    prep = models.Prep(course_id=course_id, goal=words.prep_goal, topics=[words.hard_topic], is_open=False,
                       session_id=second.id, created_at=second.started_at - timedelta(days=1))
    db.add(prep)
    db.flush()
    db.add_all(models.PrepResponse(prep_id=prep.id, student_email=student.email, needs=[0]) for student in students)
    topic = restore_plan(db, course_id, words)
    question(db, second, students, words.second_poll, words.second_options, [(0, 0, 1), (1, 1, 1)],
             slide=HARD_SLIDE, plan_item_id=topic.id)
    checked = db.query(models.Poll).filter_by(session_id=second.id).one()
    at = second.started_at
    parts = [("talk", words.talk, 20, 24, 1, None), ("question", checked.question, 10, 9, HARD_SLIDE, checked.id),
             ("break", words.pause, 10, 11, None, None), ("task", words.pairs, 5, None, None, None)]
    for position, (kind, title, minutes, took, slide, poll_id) in enumerate(parts, 1):
        ends = took and at + timedelta(minutes=took)
        db.add(models.ClassPart(course_id=course_id, session_id=second.id, position=position, kind=kind, title=title, minutes=minutes,
                                status="done" if took else "moved", started_at=at if took else None, ended_at=ends, slide=slide,
                                poll_id=poll_id, options=checked.options if poll_id else None))
        at = ends or at
    # The first student stopped after one slide, and an answer came a day later: something to continue from.
    asker, teacher = students[1 % len(students)], db.query(models.User).join(models.Course, models.Course.lecturer_email == models.User.email).filter(
        models.Course.course_id == course_id).one()
    answered_at = second.ended_at + timedelta(days=1)
    db.add(models.ForumPost(session_id=second.id, student_email=asker.email, student_name=asker.name, message=words.answered, slide=HARD_SLIDE,
                            asker_status="got_it", created_at=second.started_at, replies=[models.ForumReply(
                                author_email=teacher.email, author_name=teacher.name, created_at=answered_at,
                                message=words.answer)]))
    # Worth another look: the wrong vote on slide 2 is there already, and this student also marked the hard slide.
    db.add(models.Note(session_id=first.id, student_email=students[0].email, slide=HARD_SLIDE, bookmark=True, updated_at=first.ended_at))
    stop_early(db, second, students[0].email)
    plan_next_class(db, course_id, words)
    return [first.id, second.id]


def stop_early(db, lecture, email: str):
    db.query(models.LectureVisit).filter_by(session_id=lecture.id, student_email=email).delete()
    db.add(models.LectureVisit(session_id=lecture.id, student_email=email, slides=[1], seen_at=lecture.ended_at))


def plan_next_class(db, course_id: str, words=EN):
    """Four short parts, so a visitor can run a lecture at once. Only when nothing waits: a plan of the lecturer stays."""
    if db.query(models.ClassPart).filter_by(course_id=course_id, session_id=None).first():
        return
    missed = db.query(models.ClassPart.id).filter_by(course_id=course_id, title=words.pairs, status="moved").first()
    for position, (kind, title, minutes, extra) in enumerate((
            ("talk", words.open_question, 10, {}), ("task", words.pairs, 5, {"moved_from": missed and missed.id}),
            ("question", words.next_question, 5,
             {"options": words.next_options, "correct_option": 1}),
            ("break", words.pause, 5, {})), 1):
        db.add(models.ClassPart(course_id=course_id, position=position, kind=kind, title=title, minutes=minutes, **extra))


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


def question(db, lecture, students, text, options, rounds, **fields):
    """A closed concept question. Each round holds the choice of every student, and option 1 is correct."""
    poll = models.Poll(session_id=lecture.id, question=text, options=options, is_concept=True, correct_option=1,
                       is_active=False, round=len(rounds), **fields)
    db.add(poll)
    db.flush()
    db.add_all(models.PollVote(poll_id=poll.id, round=number, student_email=student.email, option=option)
               for number, choices in enumerate(rounds, 1) for student, option in zip(students, choices))


def clean(db, course_id: str, words=EN):
    """What visitors of the public site wrote in the two example lectures goes away. The newest text of the example itself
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
        lecture.ai_summary = None
    db.flush()


def restore_plan(db, course_id: str, words=EN) -> models.PlanItem | None:
    """Visitors of the public course may delete topics; the two of the example come back. Returns the covered one."""
    found = lectures(db, course_id, words)
    if len(found) != len(words.titles):  # the lecturer deleted or renamed one, and that choice stays
        return None
    first, second = found
    post = db.query(models.ForumPost.id).filter_by(session_id=first.id, message=words.open_question).first()
    wanted = [("lost", f"{first.id}:{HARD_SLIDE}", words.hard_topic, second.ended_at)]
    if post:
        wanted.append(("question", str(post.id), words.open_question, None))
    # Visitors share the account of the first student, so the place to continue from comes back as well.
    came = db.query(models.AttendanceRecord).filter_by(session_id=second.id).order_by(models.AttendanceRecord.id).first()
    if came and db.query(models.LectureVisit).filter_by(session_id=second.id, student_email=came.student_email).first():
        stop_early(db, second, came.student_email)
        for table in (models.SlideLook, models.SlideRequest):
            db.query(table).filter(table.session_id.in_([first.id, second.id]), table.student_email == came.student_email).delete()
    items = []
    for kind, source, label, covered_at in wanted:
        item = db.query(models.PlanItem).filter_by(course_id=course_id, kind=kind, source_id=source).first()
        if not item:
            item = models.PlanItem(course_id=course_id, kind=kind, source_id=source, label=label, session_id=first.id,
                                   slide=HARD_SLIDE, done=covered_at is not None, covered_at=covered_at)
            db.add(item)
        items.append(item)
    db.flush()
    return items[0]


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
        if not new:
            restore_plan(db, course_id, words)
    with session_factory() as db:
        add_slides(db, new, words)
