# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Read dates as people write them, and write them as browsers, feeds and people read them.

A date can be ISO (``2026-3-7``), RFC 2822 (``Sat, 07 Mar 2026 09:05:00 +0100``) or have an English month name
(``March 7, 2026``). All of them can also have a time of day, with or without an offset from UTC. In front matter anything can
be written, so what can't be read as a date gives ``None`` or an empty text in most functions, and not an error.

In this module, a *moment* is a date with a time of day.
"""

import re
from datetime import date, datetime, time, timedelta, timezone
from email.utils import format_datetime, parsedate_to_datetime
from functools import lru_cache

ISO_DAY = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)")
CLOCK = re.compile(r"([01]?\d|2[0-3])[:.](\d\d)((?::\d\d(?:\.\d+)?)?(?:Z|[+-]\d\d(?::?[0-5]\d)?)?)")
CLOCK_WITH_A_ZONE = re.compile(r"\d[:.]\d\d(?:[:.]\d\d)?\s*(?:[+-]\d{4}|UTC?|GMT|Z|[ECMP][SD]T)?")
HAS_A_CLOCK = re.compile(r"\d[:.]\d\d")
OFFSET_WITH_TOO_MANY_MINUTES = re.compile(r"\d[:.]\d\d\s*[+-]\d\d:?[6-9]\d(?!\d)")
OFFSETS = (timedelta(hours=-12), timedelta(hours=14))
MONTH_NAMES = ("%B %d, %Y", "%b %d, %Y", "%d %B %Y", "%d %b %Y")


def parse_date(value) -> date | None:
    """Read the day of a date.

    Args:
        value: What the front matter says: a text, a list of lines where only the first counts, or ``None``.

    Returns:
        The day as it is written, whatever the offset is. ``None`` if it isn't a date.

    Example:
        >>> parse_date("2026-3-7 23:30-05:00"), parse_date("March 7, 2026"), parse_date("2026-02-30")
        (datetime.date(2026, 3, 7), datetime.date(2026, 3, 7), None)
    """
    text = _text(value)
    iso = ISO_DAY.match(text)
    return _attempt(date, *map(int, iso.groups())) if iso else _parse_text_date(text)


def parse_moment(value) -> datetime | None:
    """Read a date that has a time of day.

    An ISO time may have a dot for the colon, one digit for the hour, and spaces before the offset.

    Args:
        value: What the front matter says: a text, a list of lines where only the first counts, or ``None``.

    Returns:
        The day and time, with an offset only if one is written. ``None`` if it isn't a date, or has no time that can be read.

    Example:
        >>> parse_moment("2026-03-07 9.05"), parse_moment("2026-03-07"), parse_moment("2026-03-07 25:00")
        (datetime.datetime(2026, 3, 7, 9, 5), None, None)
    """
    text = _text(value)
    iso = ISO_DAY.match(text)
    moment = _iso_moment_in(text, iso.end()) if iso else _text_moment_in(text)
    return moment if moment and _exists_everywhere(moment) and _has_a_real_offset(moment) else None


def sortable_moment(value) -> datetime:
    """Give a date a form that can be compared with all others, to sort posts.

    Times with and without an offset can't be compared in Python, so the offset is left out, and the time counts as it is
    written.

    Args:
        value: A date that ``parse_date`` can read.

    Returns:
        The day and time without an offset. A date without a time is the start of its day.

    Raises:
        TypeError: If the value isn't a date.

    Example:
        >>> sortable_moment("2026-03-07 09:05+02:00"), sortable_moment("2026-03-07")
        (datetime.datetime(2026, 3, 7, 9, 5), datetime.datetime(2026, 3, 7, 0, 0))
    """
    return (parse_moment(value) or datetime.combine(parse_date(value), time.min)).replace(tzinfo=None)


def iso_date(value) -> str:
    """Write only the day of a date, the same way for all dates. It is also a filter in templates.

    Args:
        value: What the front matter says: a text, a list of lines where only the first counts, or ``None``.

    Returns:
        The day, or an empty text if the value isn't a date.

    Example:
        >>> iso_date("2026-3-7 09:05"), iso_date("7 Mar 2026"), iso_date("soon")
        ('2026-03-07', '2026-03-07', '')
    """
    day = parse_date(value)
    return day.isoformat() if day else ""


def iso_moment(value) -> str:
    """Write a date for ``datetime=""`` and meta tags, with its time if it has one. It is also a filter in templates.

    Args:
        value: What the front matter says: a text, a list of lines where only the first counts, or ``None``.

    Returns:
        The day and time, with the offset if there is one, and with seconds unless they are 0. Only the day if there is no
        time, and an empty text if the value isn't a date.

    Example:
        >>> iso_moment("2026-03-07 9:05 +01:00"), iso_moment("March 7, 2026"), iso_moment("soon")
        ('2026-03-07T09:05+01:00', '2026-03-07', '')
    """
    moment = parse_moment(value)
    return moment.isoformat(timespec="seconds" if moment.second else "minutes") if moment else iso_date(value)


def iso_moment_with_offset(value) -> str:
    """Write a date for the sitemap, where a time must have an offset.

    Args:
        value: What the front matter says: a text, a list of lines where only the first counts, or ``None``.

    Returns:
        The same as ``iso_moment``, but only the day when the time has no offset.

    Example:
        >>> iso_moment_with_offset("2026-03-07 09:05Z"), iso_moment_with_offset("2026-03-07 09:05")
        ('2026-03-07T09:05+00:00', '2026-03-07')
    """
    moment = parse_moment(value)
    return iso_moment(value) if moment and moment.tzinfo else iso_date(value)


def readable_date(value) -> str:
    """Write a date for people. It is a filter in templates.

    Args:
        value: What the front matter says: a text, a list of lines where only the first counts, or ``None``.

    Returns:
        An ISO date with a time gets a space before the time, and loses its seconds and offset. Anything else is given back as
        it is written, also when it isn't a date. ``None`` gives an empty text.

    Example:
        >>> readable_date("2026-03-07T09:05:30+01:00"), readable_date("March 7, 2026"), readable_date("soon")
        ('2026-03-07 09:05', 'March 7, 2026', 'soon')
    """
    text = _text(value)
    moment = parse_moment(text) if ISO_DAY.match(text) else None
    return moment.replace(tzinfo=None).isoformat(" ", "minutes") if moment else text


def rss_date(value) -> str:
    """Write a date for the feed, which always needs a time and an offset.

    Args:
        value: What the front matter says: a text, a list of lines where only the first counts, or ``None``.

    Returns:
        The date as in RFC 2822. Without a time it is the start of the day, and without an offset it is UTC. An empty text if
        the value isn't a date.

    Example:
        >>> rss_date("2026-03-07"), rss_date("2026-03-07 09:05+01:00")
        ('Sat, 07 Mar 2026 00:00:00 +0000', 'Sat, 07 Mar 2026 09:05:00 +0100')
    """
    day = parse_date(value)
    return format_datetime(_in_utc_unless_told(parse_moment(value) or datetime.combine(day, time.min))) if day else ""


def unreadable_part(value) -> str:
    """Tell what in a date can't be read, so that its writer can be told.

    Args:
        value: What the front matter says: a text, a list of lines where only the first counts, or ``None``.

    Returns:
        ``date`` if it isn't a date. ``time`` if the day can be read but not everything that follows it, such as ``PM``. An
        empty text if everything can be read, or if nothing is written.

    Example:
        >>> unreadable_part("2026-02-30"), unreadable_part("2026-03-07 25:00"), unreadable_part("March 7, 2026")
        ('date', 'time', '')
    """
    text = _text(value)
    if not parse_date(text):
        return "date" if text else ""
    if ISO_DAY.match(text):
        is_read = parse_moment(text) or not ISO_DAY.sub("", text)
    else:
        clock = HAS_A_CLOCK.search(text)
        is_read = not clock or (parse_moment(text) and CLOCK_WITH_A_ZONE.fullmatch(text, clock.start()))
    return "" if is_read else "time"


def _text(value) -> str:
    """Make one text of what the front matter says.

    Args:
        value: A text, a list of lines, ``None``, or a date that YAML has read.

    Returns:
        The value, or the first line of a list, without spaces around it. An empty text if there is nothing.

    Example:
        >>> _text([" 2026-03-07 ", "more"]), _text([]), _text(None)
        ('2026-03-07', '', '')
    """
    first = value[0] if isinstance(value, list) and value else value
    return str(first or "").strip()


def _tidied(clock) -> str:
    """Write a time of day so that Python can read it: two digits for the hour, and a colon after it.

    Args:
        clock: What ``CLOCK`` found: hour, minute, and the seconds and offset.

    Returns:
        The time, with the seconds and offset as they were.

    Example:
        >>> _tidied(CLOCK.fullmatch("9.05+01:00"))
        '09:05+01:00'
    """
    hour, minute, rest = clock.groups()
    return hour.zfill(2) + ":" + minute + rest


def _iso_moment_in(text, end_of_day) -> datetime | None:
    """Read the time of a date that starts as ISO.

    Args:
        text: The whole date.
        end_of_day: Where the day ends in the text, and the time begins.

    Returns:
        The day and time. ``None`` if one of them is missing or can't be read.

    Example:
        >>> _iso_moment_in("2026-03-07T9:05", 10), _iso_moment_in("2026-03-07 soon", 10)
        (datetime.datetime(2026, 3, 7, 9, 5), None)
    """
    day, clock = parse_date(text), CLOCK.fullmatch(text[end_of_day:].lstrip("T").replace(" ", ""))
    return _attempt(datetime.fromisoformat, day.isoformat() + "T" + _tidied(clock)) if day and clock else None


def _text_moment_in(text) -> datetime | None:
    """Read the time of a date that doesn't start as ISO.

    Python would count 99 minutes in an offset as an hour and 39 minutes, so such a time isn't read.

    Args:
        text: The whole date, as in RFC 2822.

    Returns:
        The day and time. ``None`` if there is no time, if its offset has more than 59 minutes, or if it can't be read.

    Example:
        >>> _text_moment_in("7 Mar 2026 09:05"), _text_moment_in("7 Mar 2026"), _text_moment_in("7 Mar 2026 09:05 +0199")
        (datetime.datetime(2026, 3, 7, 9, 5), None, None)
    """
    has_a_time = HAS_A_CLOCK.search(text) and not OFFSET_WITH_TOO_MANY_MINUTES.search(text)
    return _attempt(parsedate_to_datetime, text) if has_a_time else None


def _exists_everywhere(moment) -> bool:
    """Tell if a time can be moved to any offset, which the first and the last year of Python can't.

    Args:
        moment: The day and time.

    Returns:
        True for the years 2 to 9998.
    """
    return date.min.year < moment.year < date.max.year


def _has_a_real_offset(moment) -> bool:
    """Tell if a time could be the time somewhere on earth, since a larger offset is a mistake.

    Args:
        moment: The day and time.

    Returns:
        True if the offset is from -12 to +14 hours, or if there is none.
    """
    first, last = OFFSETS
    return moment.tzinfo is None or first <= moment.utcoffset() <= last


def _in_utc_unless_told(moment) -> datetime:
    """Give a time an offset if it has none.

    Args:
        moment: The day and time.

    Returns:
        The same day and time, in UTC if there was no offset.
    """
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


@lru_cache(maxsize=None)
def _parse_text_date(text) -> date | None:
    """Read the day of a date that isn't ISO. It takes time to try each way to write it, so the answers are remembered.

    Args:
        text: The date, as in RFC 2822 or with an English month name, whole or as three letters.

    Returns:
        The day, or ``None`` if it isn't such a date.
    """
    moment = _attempt(parsedate_to_datetime, text)
    readings = (_attempt(datetime.strptime, text, names) for names in MONTH_NAMES)
    found = moment or next(filter(None, readings), None)
    return found.date() if found else None


def _attempt(read, *written) -> date | None:
    """Read something that may be written wrong.

    Args:
        read: The function that reads it.
        *written: What the function gets.

    Returns:
        What the function gives, or ``None`` if it raises ``OverflowError``, ``TypeError`` or ``ValueError``. Other errors go
        on to the caller.
    """
    try:
        return read(*written)
    except (OverflowError, TypeError, ValueError):
        return None
