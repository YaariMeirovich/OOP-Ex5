"""What a review is compared with, because one answer of an AI is not enough: a solution that was written without seeing the
work, and a second review. The measurements behind this are in docs/project/testing-strategy.md."""
import re

from backend.services import ai

FAR = 10  # points between two reviews: from here on the lecturer is asked to check
KEPT = 50  # solutions in memory. A whole class has the same assignment, so it is solved once
NOTHING = "NONE"
SOLVE = (
    "You prepare the reference that a reviewer of a university assignment will compare the works of students with. You do not see any work.\n"
    "1. When the assignment has questions with a definite answer (mathematics, logic, theory, output of a given code): solve every question "
    "yourself, step by step, check the result in another way, and write the main steps and the final answer of each one.\n"
    "2. When the assignment asks for a program: for every function, class or command that it asks for, write two to four checks, each with an exact "
    "input or a short series of calls, and the exact result that the requirements demand. Choose the inputs where a mistake would show: limits, "
    "special cases, repeated values, an order that matters, and every rule that the assignment states.\n"
    "If the lecturer already wrote the answers, use them. Do not add requirements that the assignment does not have. "
    "Write formulas with plain Unicode symbols (×, ≤, x²), never LaTeX. "
    f"If it has neither kind, such as an essay, answer only {NOTHING}.\n\n")
MIXED = re.compile(r"[\u05d0-\u05ea][\u0400-\u04ff\u0600-\u06ff]|[\u0400-\u04ff\u0600-\u06ff][\u05d0-\u05ea]")  # foreign letters inside a Hebrew word
_solutions: dict[tuple, str] = {}


def solution_of(key: tuple, material: str, files: list[dict], count) -> str:
    """The reference for one assignment, or an empty text. key changes with the assignment. count() is called before Gemini is asked."""
    if key not in _solutions:
        count()
        text = ai.generate([{"text": SOLVE + material}, *files], timeout=240, quick=True)  # the light model is enough here, and leaves the strong one for the works
        while len(_solutions) >= KEPT:
            _solutions.pop(next(iter(_solutions)), None)
        _solutions[key] = "" if text.strip(" .*`\n").upper() == NOTHING else text
    return _solutions[key]


def combine(first: dict, second: dict | None) -> dict:
    """The review of the main model is the one that is shown: it found wrong functions that the light model gave full points.
    When one model wrote both, the stricter one, because each point it takes has a reason that the lecturer can check.
    The other one stays beside it. Between two equal ones, the one without broken words."""
    if not second:
        return {**first, "second": None}
    kept, other = sorted((first, second), key=lambda review: (review.get("model") != ai.model(), review["score"], bool(MIXED.search(str(review)))))
    return {**kept, "second": {key: other.get(key) for key in ("score", "review", "criteria", "model", "instead")},
            "far": abs(other["score"] - kept["score"]) >= FAR}
