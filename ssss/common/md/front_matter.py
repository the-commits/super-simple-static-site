# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Front matter: read the values in it, make it, take it away, and write one line in it.

It is the lines ``Key: value`` at the top of a page, with or without ``---`` around them. The Markdown library decides where it
ends, also here, so that ssss never disagrees with it about what is text.
"""

import io
import re
from contextlib import suppress
from functools import lru_cache

import yaml

from ssss.common.md.conversion import converter
from ssss.common.md.info import one_line, without_byte_order_mark

ABOVE = {"Updated": "Date"}
INSIDE_A_TAG = r"(?:(?!-?[%#}]\}).)*"
LEADING_TAG = re.compile(r"(?:\s*\{[%#{]-|\{[%#{])" + INSIDE_A_TAG + r"(?:-[%#}]\}\s*|[%#}]\})", re.DOTALL)


def yaml_value(written) -> object:
    """Read a value in the front matter as YAML does, so that ``yes`` and ``no`` mean the same there as in ``ssss.yml``.

    Args:
        written: The value as text. What isn't a text, such as a list of lines, is given back as it is.

    Returns:
        The value: ``True`` or ``False``, a number, a date, a text, and so on. ``None`` for an empty text. A text that isn't
        YAML is given back as it is.

    Example:
        >>> yaml_value("yes"), yaml_value("5"), yaml_value("Tea: green: black")
        (True, 5, 'Tea: green: black')
    """
    try:
        return yaml.safe_load(written) if isinstance(written, str) else written
    except (yaml.YAMLError, ValueError):
        return written


def yes_or_no(written) -> bool | None:
    """Tell if a value in the front matter is a yes or a no.

    Args:
        written: The value as text, or as YAML has read it. It may be ``None`` or a list.

    Returns:
        True or False. ``None`` if the value is something else, such as a date, or if there is none.

    Example:
        >>> yes_or_no("Yes"), yes_or_no("off"), yes_or_no("2026-03-07"), yes_or_no(None)
        (True, False, None, None)
    """
    return _read_yes_or_no(written) if isinstance(written, str) else written if isinstance(written, bool) else None


@lru_cache(maxsize=None)
def _read_yes_or_no(text) -> bool | None:
    """Read a text as yes or no. The answers are remembered, since YAML is slow and most pages say the same.

    Args:
        text: The text.

    Returns:
        True or False, or ``None`` if it is something else.
    """
    value = yaml_value(text)
    return value if isinstance(value, bool) else None


def front_matter(values, encoding="utf-8") -> str:
    r"""Make front matter for a file that ssss writes itself.

    Args:
        values: The keys and their values, in the order to write them. Empty values are left out, also 0 and False, and a list
            of lines becomes one line.
        encoding: The encoding of the file. Letters that it lacks are written as escapes, which YAML understands.

    Returns:
        The front matter as YAML, with ``---`` on the lines before and after.

    Raises:
        LookupError: If Python doesn't know the encoding.

    Example:
        >>> front_matter({"title": "Tea: a guide", "description": "", "url": "/tea.html"})
        "---\ntitle: 'Tea: a guide'\nurl: /tea.html\n---\n"
    """
    said = {key: one_line(value) for key, value in values.items() if value}
    with suppress(UnicodeEncodeError):
        header = _dumped(said, allow_unicode=True)
        header.encode(encoding)
        return header
    return _dumped(said, allow_unicode=False)


def _dumped(said, allow_unicode) -> str:
    """Write values as YAML between two lines with ``---``.

    Args:
        said: The keys and their values, in the order to write them.
        allow_unicode: False writes all letters outside ASCII as escapes.

    Returns:
        The front matter. A long value isn't broken into several lines.
    """
    return "---\n" + yaml.safe_dump(said, allow_unicode=allow_unicode, sort_keys=False, width=float("inf")) + "---\n"


def header_and_body(text) -> tuple[str, str]:
    r"""Divide a page into its front matter and its text, without changing a letter.

    Args:
        text: The text of a page.

    Returns:
        The front matter, with the ``---`` or the empty line after it if there is one, and then the rest. Together they are
        the whole page. The first is empty if the page starts with its text.

    Example:
        >>> header_and_body("Title: Tea\n\nHello\n"), header_and_body("Hello\n")
        (('Title: Tea\n\n', 'Hello\n'), ('', 'Hello\n'))
    """
    lines = list(io.StringIO(text, newline=""))
    length = _length_of_header([line.rstrip("\r\n") for line in lines])
    return "".join(lines[:length]), "".join(lines[length:])


def without_front_matter(text) -> str:
    r"""Take the front matter away from a page.

    It is for copies of the text, and to see if two versions of a page have the same text. Empty lines around the text don't
    count.

    Args:
        text: The text of a page.

    Returns:
        The text without empty lines before and after, and with one line ending last. Only a line ending if there is no text.

    Example:
        >>> without_front_matter("---\nTitle: Tea\n---\n\nHello\n\n")
        'Hello\n'
    """
    lines = text.split("\n")
    return "\n".join(lines[_length_of_header(lines):]).strip("\n") + "\n"


def with_front_matter(page, key, value) -> str:
    r"""Write one line in the front matter of a page, and leave everything else as it is.

    If the key is there, in capital or small letters, its value is replaced, on the same line or on the one below. Lines that
    continue the value stay. A key that isn't there gets a line of its own at the top of the front matter, below the first
    ``---``. ``Updated`` is instead put above ``Date``, if there is one. A page without front matter gets one. A byte order
    mark stays first in the page, and a new line ends as the first line of the page does.

    Args:
        page: The text of a page, with its line endings as they are in the file.
        key: The key to write, such as ``Date``.
        value: Its value, on one line.

    Returns:
        The page with the line.

    Raises:
        ValueError: If the front matter comes after a Jinja tag or comment. A line above it would become the front matter
            instead, and the old one would be shown as text.

    Example:
        >>> with_front_matter("Title: Tea\n\nHello\n", "Date", "2026-03-07")
        'Date: 2026-03-07\nTitle: Tea\n\nHello\n'
        >>> with_front_matter("---\ndate: yes\n---\nHello\n", "Date", "2026-03-07")
        '---\ndate: 2026-03-07\n---\nHello\n'
    """
    text = without_byte_order_mark(page)
    lines = list(io.StringIO(text, newline=""))
    header = _length_of_header([line.rstrip("\r\n") for line in lines])
    if not any(line.strip(" -\r\n") for line in lines[:header]) and _has_a_header_below_tags("".join(lines[header:])):
        raise ValueError("it starts with a tag or a comment, and a new line could change its text. "
                         "Have the header at the top, with an empty line after it")
    said = _line_of(key, lines, header)
    if said is not None:
        if _is_value_below(said, lines, header):
            del lines[said + 1]
        lines[said] = re.sub(r":[^\r\n]*", lambda found: ": " + value, lines[said], count=1)
    else:
        lines.insert(_place_for(key, lines, header), key + ": " + value + _line_ending(lines) * (1 if header else 2))
    return page[:len(page) - len(text)] + "".join(lines)


def _line_of(key, lines, header) -> int | None:
    """Find the line of a key in the front matter.

    Args:
        key: The key. Upper and lower case are the same.
        lines: The lines of the page.
        header: How many of them are front matter.

    Returns:
        The number of the first line with the key, counted from 0, or ``None``.
    """
    return next((at for at in range(header) if re.match(" {0,3}" + key + ":", lines[at], re.IGNORECASE)), None)


def _is_value_below(at, lines, header) -> bool:
    """Tell if the value of a key is on the next line instead of its own.

    Args:
        at: The number of the line with the key, counted from 0.
        lines: The lines of the page.
        header: How many of them are front matter.

    Returns:
        True if nothing is written after the key, and the next line is indented by four spaces or a tab.

    Example:
        >>> _is_value_below(0, ["Date:", "    2026-01-02"], 2), _is_value_below(0, ["Date: 2026-01-02", "    more"], 2)
        (True, False)
    """
    is_empty = not lines[at].partition(":")[2].strip()
    return is_empty and at + 1 < header and re.match(r"(?: {4}| {0,3}\t)\s*\S", lines[at + 1]) is not None


def _place_for(key, lines, header) -> int:
    """Find where a new key goes in the front matter.

    Args:
        key: The key, which isn't there yet.
        lines: The lines of the page.
        header: How many of them are front matter.

    Returns:
        The number that the new line gets, counted from 0: that of the key it must be above, or else the first in the front
        matter, below its ``---``.
    """
    below = _line_of(ABOVE[key], lines, header) if key in ABOVE else None
    return below if below is not None else 1 if header > 1 and lines[0].startswith("---") else 0


def _has_a_header_below_tags(text) -> bool:
    r"""Tell if a page that starts with Jinja tags or comments has its front matter after them.

    Tags leave nothing behind when the page is rendered, so what follows them can be front matter then, though it isn't at the
    top now.

    Args:
        text: The text of a page, from its first line that isn't front matter.

    Returns:
        True if there are tags first, and front matter directly after them.

    Example:
        >>> _has_a_header_below_tags("{# Draft #}Title: Tea\n"), _has_a_header_below_tags("{# Draft #}\nHello\n")
        (True, False)
    """
    start = 0
    while tag := LEADING_TAG.match(text, start):
        start = tag.end()
    lines = text[start:].splitlines()
    return start > 0 and any(line.strip() for line in lines[:_length_of_header(lines)])


def _line_ending(lines) -> str:
    r"""Find how the lines of a page end.

    Args:
        lines: The lines of the page, with their endings.

    Returns:
        The ending of the first line, or ``\n`` if it has none.
    """
    found = re.search(r"[\r\n]+$", lines[0]) if lines else None
    return found.group() if found else "\n"


def _length_of_header(lines) -> int:
    """Count the lines that the Markdown library takes as front matter.

    Args:
        lines: The lines of the page, without their endings.

    Returns:
        How many they are, with the ``---`` or the empty line after them if there is one. 0 if the page starts with its text.
        An empty line first in the page counts as 1.

    Example:
        >>> _length_of_header(["Title: Tea", "", "Hello"]), _length_of_header(["Hello"])
        (2, 0)
    """
    md = converter("meta")
    return len(lines) - len(md.preprocessors["meta"].run([line.expandtabs(md.tab_length) for line in lines]))
