# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import re
from datetime import date, datetime, time, timedelta, timezone
from email.utils import format_datetime, parsedate_to_datetime

ISO_DAY = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)")
CLOCK = re.compile(r"([01]?\d|2[0-3])[:.](\d\d)((?::\d\d(?:\.\d+)?)?(?:Z|[+-]\d\d(?::?[0-5]\d)?)?)")
HAS_A_CLOCK = re.compile(r"\d[:.]\d\d")
OFFSET_WITH_TOO_MANY_MINUTES = re.compile(r"\d[:.]\d\d\s*[+-]\d\d:?[6-9]\d(?!\d)")
OFFSETS = (timedelta(hours=-12), timedelta(hours=14))
MONTH_NAMES = ("%B %d, %Y", "%b %d, %Y", "%d %B %Y", "%d %b %Y")


def parse_date(value) -> date | None:
    text = _text(value)
    iso = ISO_DAY.match(text)
    return _attempt(date, *map(int, iso.groups())) if iso else _parse_text_date(text)


def parse_moment(value) -> datetime | None:
    text = _text(value)
    iso = ISO_DAY.match(text)
    moment = _iso_moment_in(text, iso.end()) if iso else _text_moment_in(text)
    return moment if moment and _exists_everywhere(moment) and _has_a_real_offset(moment) else None


def sortable_moment(value) -> datetime:
    return (parse_moment(value) or datetime.combine(parse_date(value), time.min)).replace(tzinfo=None)


def iso_date(value) -> str:
    day = parse_date(value)
    return day.isoformat() if day else ""


def iso_moment(value) -> str:
    moment = parse_moment(value)
    return moment.isoformat(timespec="seconds" if moment.second else "minutes") if moment else iso_date(value)


def iso_moment_with_offset(value) -> str:
    moment = parse_moment(value)
    return iso_moment(value) if moment and moment.tzinfo else iso_date(value)


def readable_date(value) -> str:
    text = _text(value)
    moment = parse_moment(text) if ISO_DAY.match(text) else None
    return moment.replace(tzinfo=None).isoformat(" ", "minutes") if moment else text


def rss_date(value) -> str:
    day = parse_date(value)
    return format_datetime(_in_utc_unless_told(parse_moment(value) or datetime.combine(day, time.min))) if day else ""


def _text(value) -> str:
    first = value[0] if isinstance(value, list) and value else value
    return str(first or "").strip()


def _tidied(clock) -> str:
    hour, minute, rest = clock.groups()
    return hour.zfill(2) + ":" + minute + rest


def _iso_moment_in(text, end_of_day) -> datetime | None:
    day, clock = parse_date(text), CLOCK.fullmatch(text[end_of_day:].lstrip("T").replace(" ", ""))
    return _attempt(datetime.fromisoformat, day.isoformat() + "T" + _tidied(clock)) if day and clock else None


def _text_moment_in(text) -> datetime | None:
    has_a_time = HAS_A_CLOCK.search(text) and not OFFSET_WITH_TOO_MANY_MINUTES.search(text)
    return _attempt(parsedate_to_datetime, text) if has_a_time else None


def _exists_everywhere(moment) -> bool:
    return date.min.year < moment.year < date.max.year


def _has_a_real_offset(moment) -> bool:
    first, last = OFFSETS
    return moment.tzinfo is None or first <= moment.utcoffset() <= last


def _in_utc_unless_told(moment) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def _parse_text_date(text) -> date | None:
    moment = _attempt(parsedate_to_datetime, text)
    readings = (_attempt(datetime.strptime, text, names) for names in MONTH_NAMES)
    found = moment or next(filter(None, readings), None)
    return found.date() if found else None


def _attempt(read, *written) -> date | None:
    try:
        return read(*written)
    except (OverflowError, TypeError, ValueError):
        return None
