"""What the pages get about a submission: everything for the lecturer, and only published things for the student."""
import json
import zlib

from backend.core import models
from backend.core.common import iso
from backend.services import uploads


def version_of(submission: models.Submission) -> str:
    """Changes with a new upload, AI result, grade, feedback or revision request: nobody overwrites the unseen."""
    seen = repr((submission.llm_review, submission.llm_grade, submission.final_grade_approved, submission.revision,
                 submission.feedback))
    return f"{iso(submission.submitted_at)}|{submission.ai_status}|{zlib.crc32(seen.encode())}"


LECTURER_ONLY = ("score", "model", "instead", "second", "far", "not_run", "solution")  # of a review: doubts about the AI are for whoever decides


def without_score(review: str | None) -> str | None:
    """A student's copy of the review: the final grade is the lecturer's, which may differ from the AI's.
    What only the lecturer should know about the review stays out too."""
    if not review:
        return None
    data = json.loads(review)
    for criterion in data.get("criteria") or []:
        for doubt in ("unproved", "corrected"):
            criterion.pop(doubt, None)
    return json.dumps({key: value for key, value in data.items() if key not in LECTURER_ONLY}, ensure_ascii=False)


def previous_view(submission: models.Submission, student: bool) -> dict | None:
    """The last approved version before this one, with the revision request and the student's answer to it."""
    if not submission.history:
        return None
    last = submission.history[-1]
    return {"grade": last["grade"], "review": without_score(last["review"]) if student else last["review"],
            "feedback": last.get("feedback"),
            "file_url": last["filename"], "submitted_at": last["submitted_at"], "revision": last["revision"]}


def lecturer_view(submission: models.Submission, name: str | None) -> dict:
    return {"id": submission.id, "student_email": submission.student_email,
            "student_name": name or submission.student_email, "file_url": submission.filename,
            "llm_grade": submission.llm_grade, "llm_review": submission.llm_review, "feedback": submission.feedback,
            "final_grade_approved": submission.final_grade_approved, "held": submission.held is not None,
            "ai_status": submission.ai_status,
            "ai_error": submission.ai_error, "extraction_note": submission.extraction_note,
            "submitted_at": iso(submission.submitted_at), "due_date": submission.due, "imported": submission.imported,
            "version": version_of(submission),
            "revision": submission.revision if submission.final_grade_approved else None,
            "previous": previous_view(submission, student=False)}


def student_view(submission: models.Submission) -> dict:
    """Before the grade is published the student learns only that the work arrived, or that the file is unreadable."""
    approved = submission.published
    unreadable = submission.ai_status == "pending_content"
    review = without_score(submission.llm_review) if approved else None
    return {"submitted": True, "id": submission.id, "file_url": submission.filename,
            "can_view": uploads.can_view(submission.stored_path), "lecturer_was_first": submission.lecturer_was_first,
            "llm_grade": submission.llm_grade if approved else None,
            "llm_review": review, "feedback": submission.feedback if approved else None,
            "final_grade_approved": approved,
            "ai_status": "pending_content" if unreadable else "reviewed" if review else "pending",
            "ai_error": submission.ai_error if unreadable else None,
            "submitted_at": iso(submission.submitted_at), "due_date": submission.due, "imported": submission.imported,
            "revision": submission.open_revision,
            "previous": previous_view(submission, student=True)}  # its grade counts until the new one is approved
