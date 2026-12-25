# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import io
import re
from contextlib import suppress

import markdown
import yaml

from ssss.common.md.info import one_line, without_byte_order_mark

BELOW = {"Updated": "Date"}
INSIDE_A_TAG = r"(?:(?!-?[%#}]\}).)*"
LEADING_TAG = re.compile(r"(?:\s*\{[%#{]-|\{[%#{])" + INSIDE_A_TAG + r"(?:-[%#}]\}\s*|[%#}]\})", re.DOTALL)


def yaml_value(written) -> object:
    try:
        return yaml.safe_load(written) if isinstance(written, str) else written
    except (yaml.YAMLError, ValueError):
        return written


def yes_or_no(written) -> bool | None:
    value = yaml_value(written)
    return value if isinstance(value, bool) else None


def front_matter(values, encoding="utf-8") -> str:
    said = {key: one_line(value) for key, value in values.items() if value}
    with suppress(UnicodeEncodeError):
        header = _dumped(said, allow_unicode=True)
        header.encode(encoding)
        return header
    return _dumped(said, allow_unicode=False)


def _dumped(said, allow_unicode) -> str:
    return "---\n" + yaml.safe_dump(said, allow_unicode=allow_unicode, sort_keys=False, width=float("inf")) + "---\n"


def header_and_body(text) -> tuple[str, str]:
    lines = text.splitlines(keepends=True)
    length = _length_of_header([line.rstrip("\r\n") for line in lines])
    return "".join(lines[:length]), "".join(lines[length:])


def without_front_matter(text) -> str:
    lines = text.split("\n")
    return "\n".join(lines[_length_of_header(lines):]).strip("\n") + "\n"


def with_front_matter(page, key, value) -> str:
    text = without_byte_order_mark(page)
    lines = list(io.StringIO(text, newline=""))
    header = _length_of_header([line.rstrip("\r\n") for line in lines])
    if not any(line.strip(" -\r\n") for line in lines[:header]) and _has_a_header_below_tags("".join(lines[header:])):
        raise ValueError("it starts with a tag or a comment, and a new line could change its text. "
                         "Have the header at the top, with an empty line after it")
    said = _line_of(key, lines, header)
    if said is not None:
        lines[said] = re.sub(r":[^\r\n]*", lambda found: ": " + value, lines[said], count=1)
    else:
        _insert(lines, _place_for(key, lines, header), key + ": " + value, 1 if header else 2)
    return page[:len(page) - len(text)] + "".join(lines)


def _line_of(key, lines, header) -> int | None:
    return next((at for at in range(header) if re.match(" {0,3}" + key + ":", lines[at], re.IGNORECASE)), None)


def _place_for(key, lines, header) -> int:
    above = _line_of(BELOW[key], lines, header) if key in BELOW else None
    if above is None:
        return 1 if header > 1 and lines[0].startswith("---") else 0
    return next((at for at in range(above + 1, header) if not lines[at].startswith((" " * 4, "\t"))), header)


def _insert(lines, at, line, endings):
    ending = _line_ending(lines)
    if at and not lines[at - 1].endswith(("\r", "\n")):
        lines[at - 1] += ending
        ending = ""
    lines.insert(at, line + ending * endings)


def _has_a_header_below_tags(text) -> bool:
    start = 0
    while tag := LEADING_TAG.match(text, start):
        start = tag.end()
    lines = text[start:].splitlines()
    return start > 0 and any(line.strip() for line in lines[:_length_of_header(lines)])


def _line_ending(lines) -> str:
    found = re.search(r"[\r\n]+$", lines[0]) if lines else None
    return found.group() if found else "\n"


def _length_of_header(lines) -> int:
    md = markdown.Markdown(extensions=["meta"])
    return len(lines) - len(md.preprocessors["meta"].run([line.expandtabs(md.tab_length) for line in lines]))
