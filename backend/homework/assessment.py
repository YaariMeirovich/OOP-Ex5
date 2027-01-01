"""What is kept from an answer of Gemini about one work. Nothing in it is trusted: numbers, quotes and sums are checked here."""
import math
import re
from dataclasses import asdict, dataclass, field

from backend.services import ai

MAX_QUOTES, MIN_QUOTE = 3, 8  # quotes for one criterion, and characters: a shorter one is found everywhere


def plain(text: str) -> str:
    return re.sub(r"\s+", "", text).lower()


def number(value) -> float | None:
    valid = isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    return value if valid else None


def items(value, kind: type) -> list:
    return [item for item in value if isinstance(item, kind)][:30] if isinstance(value, list) else []


@dataclass
class Criterion:
    """One line of the breakdown, with quotes from the work that its points stand on."""
    name: str
    score: float | None
    max_score: float | None
    notes: str
    evidence: list[str] = field(default_factory=list)
    unproved: bool | None = None  # all its quotes were invented, and the lecturer is told. None: nothing was checked
    corrected: bool = False       # the points were outside the range, and the lecturer is told

    @classmethod
    def read(cls, data: dict) -> "Criterion":
        """24 points out of 20 become 20."""
        quotes = [quote[:500] for quote in items(data.get("evidence"), str)][:MAX_QUOTES]
        criterion = cls(str(data.get("name") or "")[:200], number(data.get("score")), number(data.get("max_score")),
                        str(data.get("notes") or "")[:1000], quotes)
        if criterion.has_points and criterion.max_score >= 0 and not criterion.in_range:
            criterion.score, criterion.corrected = min(max(criterion.score, 0), criterion.max_score), True
        return criterion

    @property
    def has_points(self) -> bool:
        return self.score is not None and self.max_score is not None

    @property
    def in_range(self) -> bool:
        return self.has_points and 0 <= self.score <= self.max_score

    def check_quotes(self, work: str, pictures: bool):
        """Keep only quotes that are really in the work. With pictures a quote may come from a photo of the notebook:
        it is not shown, because it was not checked, and not called invented."""
        quotes = self.evidence
        self.evidence = [quote for quote in quotes if len(plain(quote)) >= MIN_QUOTE and plain(quote) in work]
        self.unproved = bool(quotes) and not self.evidence and not pictures

    def view(self) -> dict:
        """Without the marks that say nothing."""
        silent = {"unproved": None, "corrected": False}
        return {key: value for key, value in asdict(self).items() if key not in silent or value is not silent[key]}


@dataclass
class Assessment:
    score: int
    review: str
    criteria: list[Criterion]
    strengths: list[str]
    improvements: list[str]

    @classmethod
    def read(cls, reply: str, answer: str = "", pictures: bool = False) -> "Assessment":
        """Raises ValueError when there is no usable review. answer: the text of the work, if it has one."""
        data = ai.read_json(reply)
        if not isinstance(data, dict):
            raise ValueError("no JSON object")
        score, review = number(data.get("score")), data.get("review")
        if score is None or not 0 <= score <= 100:
            raise ValueError("no valid score")
        if not isinstance(review, str) or not review.strip():
            raise ValueError("no review text")
        criteria = [Criterion.read(item) for item in items(data.get("criteria"), dict)]
        if answer:
            work = plain(answer)
            for criterion in criteria:
                criterion.check_quotes(work, pictures)
        strengths, improvements = ([text[:1000] for text in items(data.get(name), str)] for name in ("strengths", "improvements"))
        assessment = cls(round(score), review.strip()[:12000], criteria, strengths, improvements)
        assessment.add_up()
        return assessment

    def add_up(self):
        """The sum of a full breakdown to 100 points. A model that adds up wrong does not change the grade."""
        full = self.criteria and all(criterion.in_range for criterion in self.criteria)
        if full and abs(sum(criterion.max_score for criterion in self.criteria) - 100) < 0.01:
            self.score = round(sum(criterion.score for criterion in self.criteria))

    def view(self) -> dict:
        """As it is saved with the submission, and as the page expects it."""
        return {**asdict(self), "criteria": [criterion.view() for criterion in self.criteria]}
