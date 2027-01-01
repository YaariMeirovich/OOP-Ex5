"""What the AI review reads: one submission next to its assignment, without the names and emails of people."""
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy.orm import Session

from backend.core import models
from backend.core.common import course_people, names_in
from backend.services import uploads
from backend.services.attachments import answer_files
from backend.services.redaction import redact

MAX_ANSWER = 400_000  # characters: a whole repository of a course fits
MAX_NAMES = 400  # of files, in the list that goes before the work


def names_by_email(db: Session, submissions) -> dict[str, str]:
    """submissions: of one assignment."""
    return names_in(db, submissions[0].assignment.course_id, [s.student_email for s in submissions]) if submissions else {}


def names_to_hide(db: Session, submission: models.Submission) -> list[str]:
    """The student, and everybody of the course with a full name: a work of two names the partner too. One word alone may be
    a word of the code, so it is hidden only when it is the name of this student."""
    own = names_by_email(db, [submission])
    others = course_people(db, submission.assignment.course_id).values()
    return list(dict.fromkeys([*own.values(), *(name for name in others if len(name.split()) > 1)]))


def instructions_of(assignment: models.Assignment, file_text: str | None = None) -> str:
    """file_text: what the file of the assignment says, when it was just read again."""
    return (
        f"{assignment.description}\n\n{file_text or assignment.reference_text}".strip() or f"Assignment title: {assignment.title}"
    )


def whole_text(stored: str, saved: str) -> str:
    """The database keeps the start of a long work. The reviewer reads all of it, from the file."""
    path = uploads.path_of(stored)
    # an older version read less of these
    if not path or len(saved) < uploads.MAX_TEXT and path.suffix.lower() not in (".docx", ".ipynb", ".pdf"):
        return saved
    return uploads.extract_text(path, MAX_ANSWER)[0] or saved


def file_list(stored: str, answer: str) -> str:
    """Every file of a repository, and which ones the reviewer does not get, so it never guesses what is in them."""
    names = uploads.files_in(stored)
    if not names:
        return ""
    seen = [name for name in names if Path(name).suffix.lower() in uploads.PICTURES][:uploads.MOST_PICTURES]
    lines = [
        name if f"### {name}\n" in answer else f"{name} (picture)" if name in seen else f"{name} (NOT INCLUDED)" for name in names
    ]
    more = f"\n... and {len(names) - MAX_NAMES} more files" if len(names) > MAX_NAMES else ""
    return "ALL FILES OF THE WORK:\n" + "\n".join(lines[:MAX_NAMES]) + more + "\n\n"


@dataclass
class Work:
    """One submission as Gemini gets it: without names and emails, next to the assignment it answers."""
    instructions: str
    rubric: str
    brief: str | None       # the stored file of the assignment
    answer: str
    listed: str             # the names of all its files
    pictures: list[dict]    # what Gemini has to look at by itself

    @classmethod
    def of(cls, submission: models.Submission, names: list[str]) -> "Work":
        assignment, stored = submission.assignment, submission.stored_path
        text = whole_text(stored, submission.extracted_text)
        answer = redact(text, names)
        instructions = instructions_of(assignment, whole_text(assignment.reference_path, assignment.reference_text))
        return cls(instructions, assignment.rubric, assignment.reference_path, answer,
                   redact(file_list(stored, text[:MAX_ANSWER]), names),
                   answer_files(stored, bool(answer.strip())))

    @property
    def key(self) -> tuple:
        """Changes with the assignment, and is the same for a whole class."""
        return self.instructions, self.rubric, self.brief
