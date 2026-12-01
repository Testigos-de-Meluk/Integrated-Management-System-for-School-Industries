"""Report weeks: Monday to Sunday in Colombian time."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from modules.shared_kernel.domain.document_numbers import BUSINESS_TIMEZONE
from modules.shared_kernel.domain.exceptions import ValidationError


@dataclass(frozen=True, slots=True)
class ReportWeek:
    first_day: date  # Monday
    last_day: date  # Sunday

    @property
    def start(self) -> datetime:
        return datetime.combine(self.first_day, time.min, tzinfo=BUSINESS_TIMEZONE)

    @property
    def end(self) -> datetime:
        """Exclusive: the next Monday at 00:00."""
        return self.start + timedelta(days=7)

    @property
    def previous(self) -> "ReportWeek":
        return week_of(self.first_day - timedelta(days=7))


def week_of(day: date) -> ReportWeek:
    monday = day - timedelta(days=day.weekday())
    return ReportWeek(monday, monday + timedelta(days=6))


def requested_week(day: date | None, today: date) -> ReportWeek:
    """The week that contains ``day`` (this week by default); never a future week."""
    week = week_of(day or today)
    if week.first_day > today:
        raise ValidationError.for_field("week", "No se puede consultar una semana futura.")
    return week
