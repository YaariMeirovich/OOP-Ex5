"""Compares the check-ins with the number of people that the lecturer counted in the room."""
from dataclasses import dataclass


@dataclass(frozen=True)
class RoomCheck:
    """Photo estimates and people at home never enter here.

    scanned already includes the no_phone students: they sit in the room and the lecturer added them. A late student
    may have been counted or not, so late students can explain a higher number of people, and nothing else."""
    scanned: int
    people: int | None = None  # None = the lecturer did not count yet
    no_phone: int = 0
    late: int = 0

    @property
    def status(self) -> str:
        if self.people is None:
            return "no_count"
        if self.scanned > self.people:
            return "more_checkins"
        return "match" if self.people <= self.scanned + self.late else "more_people"

    @property
    def uncounted(self) -> bool:
        return self.status == "no_count" and self.scanned > 0  # an empty list needs no headcount

    @property
    def too_many(self) -> bool:
        return self.status == "more_checkins"

    @property
    def message(self) -> str:
        scanned, people = self.scanned, self.people
        if self.status == "no_count":
            return "Count the students in the room, without yourself, and type the number."
        if self.status == "more_checkins":
            return (f"{scanned} checked in but {people} {'student was' if people == 1 else 'students were'} counted. "
                    "Restart attendance, count again, or approve with the discrepancy noted.")
        if self.status == "more_people":
            missing = people - scanned
            text = (f"{people} {'student' if people == 1 else 'students'} counted, {scanned} checked in. "
                    f"{missing} {'student' if missing == 1 else 'students'} did not check in.")
            return text + (f" You added {self.late} as late, who may be among them." if self.late else "")
        if people > scanned:
            return f"{people} counted: {scanned} checked in and {people - scanned} added as late."
        return f"{scanned} {'check-in matches' if scanned == 1 else 'check-ins match'} the headcount."

    def as_dict(self) -> dict:
        return {"status": self.status, "scanned": self.scanned, "people": self.people, "without_phone": self.no_phone,
                "late": self.late, "difference": None if self.people is None else abs(self.scanned - self.people),
                "message": self.message}
