"""Due dates: the only place that reads them."""
import re
from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

ISRAEL = ZoneInfo("Asia/Jerusalem")  # for a due date without an hour, when there is no reader whose clock could decide


def due_moment(due: str) -> tuple[datetime, bool]:
    """ValueError for any text that is not a due date.

    "2027-01-03T21:59Z" is a moment in UTC. "2027-01-03", from before there was an hour, lasts until the end of that day
    where the reader is. The second value says whether it is such a day."""
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", due):
        return datetime.combine(datetime.strptime(due, "%Y-%m-%d"), time.max), True
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}Z", due):
        raise ValueError("Use YYYY-MM-DDTHH:MMZ or YYYY-MM-DD")
    moment = datetime.strptime(due, "%Y-%m-%dT%H:%MZ")
    if not 1 < moment.year < 9999:
        raise ValueError("No time zone can show this year")
    return moment, False


def due_utc(due: str) -> datetime:
    """The same moment in UTC, for what the server does by itself when it comes."""
    moment, whole_day = due_moment(due)
    return moment.replace(tzinfo=ISRAEL).astimezone(timezone.utc).replace(tzinfo=None) if whole_day else moment
