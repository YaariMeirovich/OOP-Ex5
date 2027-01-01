"""The clock of whoever downloads a file. The database keeps UTC."""
from datetime import datetime, timedelta, timezone
from functools import cache
from typing import Annotated
from zoneinfo import ZoneInfo, available_timezones

from fastapi import Depends, Query


@cache
def zone_names() -> set[str]:
    return available_timezones()


class Clock:
    """With the name of a time zone, a lecture of the summer keeps its hour in a file that is downloaded in the winter.
    offset is minutes east of UTC: for a browser that does not name its zone."""

    def __init__(self, offset: int = 0, zone: str | None = None):
        self.offset, self.zone = offset, ZoneInfo(zone) if zone in zone_names() else None

    def local(self, moment: datetime) -> datetime:
        if self.zone:
            return moment.replace(tzinfo=timezone.utc).astimezone(self.zone).replace(tzinfo=None)
        return moment + timedelta(minutes=self.offset)

    @property
    def name(self) -> str:
        if self.zone:
            return "Israel time" if self.zone.key in ("Asia/Jerusalem", "Israel") else self.zone.key
        hours, minutes = divmod(abs(self.offset), 60)
        return f"UTC{'-' if self.offset < 0 else '+'}{hours:02d}:{minutes:02d}" if self.offset else "UTC"


UTC = Clock()


def clock_of(
    utc_offset: Annotated[int, Query(ge=-840, le=840)] = 0, time_zone: Annotated[str | None, Query(max_length=64)] = None
) -> Clock:
    return Clock(utc_offset, time_zone)


ReaderClock = Annotated[Clock, Depends(clock_of)]
