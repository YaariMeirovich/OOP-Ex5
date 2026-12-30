"""When an approved grade reaches the student: at once after the due date, or for the whole class when the date passes."""
from sqlalchemy.orm import Session

from backend.core import models
from backend.core.common import course_members, iso, notify
from backend.homework import email_updates
from backend.homework.due import due_utc


def tell_grade(db: Session, submission: models.Submission):
    assignment, asked = submission.assignment, bool(submission.revision)
    if submission.student_email not in course_members(db, assignment.course_id):
        return
    notify(db, [submission.student_email], assignment.course_id, "revision_requested" if asked else "grade_approved",
           "Grade approved, revision requested" if asked else "Assignment grade approved",
           f"Your grade for {assignment.title} is available", "assignment", assignment.id)
    email_updates.add(db, assignment, submission.student_email, "revision" if asked else "grade", iso(submission.submitted_at))


def publish_grades(db: Session, assignment: models.Assignment) -> bool:
    """After the due date the approved grades that waited for it come out together. Grades nobody approved stay hidden."""
    waiting = [submission for submission in assignment.submissions if submission.held]
    if not waiting or models.utcnow() <= due_utc(assignment.due_date):
        return False
    for submission in waiting:
        submission.held = None
        tell_grade(db, submission)
    return True
