"""When a reminder is due next. The times of the day are the reader's: 20:00
stays 20:00 when the clocks change."""

from calendar import monthrange
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

FREQUENCIES = ('daily', 'weekly', 'biweekly', 'monthly')
WEEKDAYS = ('MO', 'TU', 'WE', 'TH', 'FR', 'SA', 'SU')


def known_zone(name):
    try:
        return bool(ZoneInfo(name))
    except (KeyError, ValueError, OSError):  # not found, or not a name at all
        return False


def local(moment, zone):
    """A UTC time of the database in the reader's time zone."""
    return moment.replace(tzinfo=timezone.utc).astimezone(ZoneInfo(zone))


def first_day(reminder, now):
    """The first day to come that is one of the reminder's days of the week."""
    day = local(now, reminder.timezone)
    if day.strftime('%H:%M') >= reminder.time:
        day += timedelta(days=1)
    while reminder.days and day.weekday() not in reminder.weekdays():
        day += timedelta(days=1)
    return day.date()


def _fits(reminder, day):
    if reminder.frequency == 'daily':
        return True
    if reminder.frequency == 'monthly':
        return day.day == min(reminder.month_day, monthrange(day.year, day.month)[1])
    if day.weekday() not in reminder.weekdays():
        return False
    if reminder.frequency == 'weekly':
        return True
    # Every other week, counted from the week it was set in.
    first = reminder.started - timedelta(days=reminder.started.weekday())
    return ((day - first).days // 7) % 2 == 0


def following(reminder, after):
    """The first time after *after* (both UTC, without a zone, as kept)."""
    zone = ZoneInfo(reminder.timezone)
    day = local(after, reminder.timezone).date()
    clock = time(*map(int, reminder.time.split(':')))
    for _day in range(64):
        if _fits(reminder, day):
            moment = datetime.combine(day, clock, zone).astimezone(timezone.utc).replace(tzinfo=None)
            if moment > after:
                return moment
        day += timedelta(days=1)
    raise ValueError('no day fits the reminder')


def rule(reminder):
    """The same schedule for a calendar (iCalendar's RRULE)."""
    if reminder.frequency == 'daily':
        return 'FREQ=DAILY'
    if reminder.frequency == 'monthly':
        return 'FREQ=MONTHLY;BYMONTHDAY={}'.format(reminder.month_day)
    days = ','.join(WEEKDAYS[day] for day in reminder.weekdays())
    return 'FREQ=WEEKLY;{}WKST=MO;BYDAY={}'.format('INTERVAL=2;' if reminder.frequency == 'biweekly' else '', days)
