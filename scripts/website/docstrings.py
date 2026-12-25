# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Docstrings in Google style, as Markdown."""

import re
from textwrap import dedent

SECTION = re.compile(r"^(Attributes|Args|Returns|Yields|Raises|Example):\n((?:(?: {4}.*)?(?:\n|\Z))+)", re.MULTILINE)
TABLES = {"Attributes": ("Attribute", "What it is"), "Args": ("Argument", "What it is"), "Raises": ("Raises", "When")}
ENTRY = re.compile(r"^(\*{0,2}[\w.]+)(?: \([^)]*\))?:(?: |$)", re.MULTILINE)


def as_markdown(docstring) -> str:
    """Give a docstring the form of the documentation site.

    Args:
        docstring: The text, without the spaces that all its lines start with.

    Returns:
        Markdown, with tables for arguments and errors, and the example as code.

    Raises:
        ValueError: If a line in a table has no name, since it would disappear.

    Example:
        >>> as_markdown("Add one to ``a``.")
        'Add one to `a`.'
    """
    text = SECTION.sub(lambda section: _section(section.group(1), dedent(section.group(2)).strip()) + "\n\n", docstring + "\n")
    return re.sub(r"``(.+?)``(?!`)", r"`\1`", text).strip()


def _section(name, text) -> str:
    """Write one section.

    Args:
        name: Its name, such as ``Args``.
        text: What it holds.

    Returns:
        The section as Markdown.
    """
    if name == "Example":
        return "```python\n" + text + "\n```"
    if name in TABLES:
        return _table(*TABLES[name], text)
    return "**" + name + ":** " + text


def _table(name, meaning, text) -> str:
    """Write names and what they mean as a table.

    Args:
        name: The heading of the first column.
        meaning: The heading of the second.
        text: Lines such as ``path: Where to look.``, which can go on in the lines below.

    Returns:
        The table.

    Raises:
        ValueError: If a line that isn't indented has no name.
    """
    nameless = [line for line in text.splitlines() if line.strip() and line[0] != " " and not ENTRY.match(line)]
    if nameless:
        raise ValueError("a line under " + name + " needs a name and a colon: " + nameless[0])
    _, *parts = ENTRY.split(text)
    rows = ["| `" + entry + "` | " + " ".join(said.split()).replace("|", r"\|") + " |"
            for entry, said in zip(parts[::2], parts[1::2])]
    return "\n".join(["| " + name + " | " + meaning + " |", "|---|---|", *rows])
