# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import re
from datetime import date, datetime
from email.utils import parsedate_to_datetime

import markdown

from ssss.common.application.variables import application_default_encoding


def read_meta(path, encoding=application_default_encoding()) -> dict:
    """Return the frontmatter of a Markdown file, with single values unwrapped.

    Only the header (up to the first blank line, where the ``meta`` extension
    stops) is read and parsed, not the body.
    """
    meta_md = markdown.Markdown(extensions=["meta"])
    meta_md.convert(_read_header(path, encoding))

    meta = dict(meta_md.Meta)
    for key, value in meta.items():
        if isinstance(value, list) and len(value) == 1:
            meta[key] = value[0]
    return meta


def _read_header(path, encoding) -> str:
    lines = []
    with open(path, "r", encoding=encoding) as file:
        for line in file:
            if not line.strip():
                break
            lines.append(line)
    return "".join(lines)


def parse_date(value) -> date | None:
    """Parse a frontmatter date for sorting; return None if it isn't a date.

    Accepts ISO dates with or without zero padding (``2026-7-1``, optionally
    followed by a time), RFC 2822 dates (``Wed, 29 Jul 2026 10:00:00 +0200``)
    and English month-name dates (``July 29, 2026``, ``29 Jul 2026``). A
    multi-line value uses its first line.
    """
    if isinstance(value, list):
        value = value[0] if value else None
    if not value:
        return None
    value = str(value).strip()

    iso = re.match(r"(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)", value)
    if iso:
        return _make_date(int(iso.group(1)), int(iso.group(2)), int(iso.group(3)))
    return _parse_text_date(value)


def iso_date(value) -> str:
    """Write a frontmatter date as ``2026-07-29``; empty if ``parse_date`` can't read it."""
    parsed = parse_date(value)
    return parsed.isoformat() if parsed else ""


def _make_date(year, month, day) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _parse_text_date(value) -> date | None:
    try:
        return parsedate_to_datetime(value).date()
    except (TypeError, ValueError):
        pass

    for date_format in ("%B %d, %Y", "%b %d, %Y", "%d %B %Y", "%d %b %Y"):
        try:
            return datetime.strptime(value, date_format).date()
        except ValueError:
            pass
    return None


def title_from_name(name) -> str:
    """A title for a page without one, from the name of its file or directory: ``user-guide`` becomes User Guide."""
    return name.replace("-", " ").title()


def markdown_escape(value) -> str:
    """Escape text so it renders literally inside Markdown, e.g. in link text."""
    text = str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return re.sub(r"([\\`*_{}\[\]()#+\-.!])", r"\\\1", text)
