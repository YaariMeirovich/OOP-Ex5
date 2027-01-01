"""What a review is compared with, because one answer of an AI is not enough: a solution that was written without seeing the
work, and a second review. The measurements behind this are in docs/project/testing-strategy.md."""
import logging
import re
import time

from backend.homework.assessment import Assessment
from backend.homework.review_prompt import lecturer_file, material, review_parts
from backend.homework.work import Work
from backend.services import ai
from backend.services.attachments import brief_files

log = logging.getLogger("smartclass.review")

FAR = 10  # points between two reviews: from here on the lecturer is asked to check
KEPT = 50  # solutions in memory. A whole class has the same assignment, so it is solved once
MAX_SOLUTION = 12_000  # characters of the solution that are kept for the lecturer
NOTHING = "NONE"
SOLVE = (
    "You prepare the reference that a reviewer of a university assignment will compare the works of students with. You do not "
    "see any work.\n"
    "1. When the assignment has questions with a definite answer (mathematics, logic, theory, output of a given code): solve "
    "every question yourself, step by step, check the result in another way, and write the main steps and the final answer of "
    "each one.\n"
    "2. When the assignment asks for a program: for every function, class or command that it asks for, write two to four checks, "
    "each with an exact input or a short series of calls, and the exact result that the requirements demand. Choose the inputs "
    "where a mistake would show: limits, special cases, repeated values, an order that matters, and every rule that the "
    "assignment states.\n"
    "If the lecturer already wrote the answers, use them. Do not add requirements that the assignment does not have. "
    "Write formulas with plain Unicode symbols (×, ≤, x²), never LaTeX. "
    f"If it has neither kind, such as an essay, answer only {NOTHING}.\n\n"
)
# foreign letters inside a Hebrew word
MIXED = re.compile(r"[\u05d0-\u05ea][\u0400-\u04ff\u0600-\u06ff]|[\u0400-\u04ff\u0600-\u06ff][\u05d0-\u05ea]")


class Solutions:
    """The references that were already written, one for each assignment."""

    def __init__(self):
        self._written: dict[tuple, str] = {}

    def of(self, work: Work, brief: list[dict], count) -> str:
        """An empty text when there is nothing to solve. count() is called before Gemini is asked."""
        if work.key not in self._written:
            count()
            # The light model is enough here, and leaves the strong one for the works.
            text = ai.generate([{"text": SOLVE + material(work)}, *lecturer_file(brief)], timeout=240, quick=True)
            while len(self._written) >= KEPT:
                self._written.pop(next(iter(self._written)), None)
            self._written[work.key] = "" if text.strip(" .*`\n").upper() == NOTHING else text
        return self._written[work.key]

    def clear(self):
        self._written.clear()


solutions = Solutions()


class Reviewer:
    """Solves the assignment without the work, then reviews the work twice: with the main model and with the light one.

    On the free plan of Google the main model has 20 requests a day, so each work takes only one of them.
    may_ask() counts a call and says if one more is allowed.
    waits: how long each question may wait for Google. Nobody looks at the page while a class is reviewed in the background."""

    def __init__(self, work: Work, may_ask, waits: tuple = ()):
        self.work, self.may_ask, self.waits = work, may_ask, waits
        self.brief, self.solution = [], ""

    def assess(self) -> dict:
        self.brief = brief_files(self.work.brief)
        self.solution = self._patiently(lambda: solutions.of(self.work, self.brief, self.may_ask), self.waits)
        self.may_ask()
        first = self._patiently(self.ask, self.waits)
        return {**combine(first, self._second()), "solution": self.solution[:MAX_SOLUTION]}

    def _second(self) -> dict | None:
        """One review is enough to go on: when the second one does not come, the lecturer is told."""
        if not self.may_ask():
            return None
        try:
            return self._patiently(lambda: self.ask(quick=True), self.waits or ai.WAITS[:1])
        except (ai.GeminiError, ValueError, TypeError) as error:
            log.warning("No second review: %s", error)
            return None

    def ask(self, quick: bool = False) -> dict:
        finish = {}
        parts = review_parts(self.work, self.brief, self.solution)
        reply = ai.generate(parts, json_mode=True, timeout=420, finish=finish, quick=quick)
        return {**Assessment.read(reply, self.work.answer, bool(self.work.pictures)).view(), "model": finish.get("model"),
                # why the main model did not answer. The light one is not missed
                "instead": None if quick else finish.get("instead")}

    @staticmethod
    def _patiently(ask, waits: tuple):
        return ai.patiently(lambda _: ask(), time.sleep, waits)


def combine(first: dict, second: dict | None) -> dict:
    """The review of the main model is the one that is shown: it found wrong functions that the light model gave full points.
    When one model wrote both, the stricter one, because each point it takes has a reason that the lecturer can check.
    The other one stays beside it. Between two equal ones, the one without broken words."""
    if not second:
        return {**first, "second": None}
    kept, other = sorted(
        (first, second), key=lambda review: (review.get("model") != ai.model(), review["score"], bool(MIXED.search(str(review))))
    )
    return {**kept, "second": {key: other.get(key) for key in ("score", "review", "criteria", "model", "instead")},
            "far": abs(other["score"] - kept["score"]) >= FAR}
