# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Read what a page says about itself, and write names and titles as text."""

import io
import re
from itertools import takewhile
from pathlib import Path

from ssss.common.application.variables import application_default_encoding
from ssss.common.md.conversion import converter

BYTE_ORDER_MARK = "\ufeff"


def read_text(path, encoding=application_default_encoding()) -> str:
    r"""Read a page or another text file.

    Args:
        path: The file.
        encoding: Its encoding.

    Returns:
        The text, without a byte order mark, and with ``\n`` at the end of every line whatever the file has.

    Raises:
        OSError: If the file can't be read.
        UnicodeError: If the file has another encoding. The message names the file.
    """
    try:
        return without_byte_order_mark(Path(path).read_text(encoding=encoding))
    except UnicodeError as e:
        raise _unable_to_decode(path, e) from e


def _unable_to_decode(path, reason) -> UnicodeError:
    """Make an error that says which file has the wrong encoding, since the error from Python doesn't.

    Args:
        path: The file.
        reason: The error from Python.

    Returns:
        The error, to raise.
    """
    return UnicodeError("Unable to decode " + str(path) + ": " + str(reason))


def without_byte_order_mark(text) -> str:
    r"""Take away the mark that some editors put first in a file. With it, the first line isn't seen as front matter.

    Args:
        text: The text of a file.

    Returns:
        The text without the mark, or as it is if it has none.

    Example:
        >>> without_byte_order_mark("\ufeffTitle: Tea"), without_byte_order_mark("Title: Tea")
        ('Title: Tea', 'Title: Tea')
    """
    return text.removeprefix(BYTE_ORDER_MARK)


def one_line(value) -> str | None:
    """Join a value that is written on several lines in the front matter.

    Args:
        value: A list of lines, or any other value.

    Returns:
        The lines with a space between them. Any other value, such as a text or ``None``, is given back as it is.

    Example:
        >>> one_line(["Green tea", "and black"]), one_line("Tea"), one_line(None)
        ('Green tea and black', 'Tea', None)
    """
    return " ".join(value) if isinstance(value, list) else value


def read_meta(path, encoding=application_default_encoding()) -> dict:
    """Read the front matter of a page from its file, and no more of the file than needed.

    Args:
        path: The file.
        encoding: Its encoding.

    Returns:
        The keys and their values, as from ``meta_of``.

    Raises:
        OSError: If the file can't be read.
        UnicodeError: If the beginning of the file has another encoding. The message names the file. A wrong letter far down in
            the text isn't noticed.
    """
    try:
        return meta_of(_read_header(path, encoding))
    except UnicodeError as e:
        raise _unable_to_decode(path, e) from e


def meta_of(text) -> dict:
    r"""Read the front matter of a page.

    Args:
        text: The text of the page. Only what comes before the first empty line is read.

    Returns:
        The keys in small letters, and their values as text. A value on several lines is a list of them, and so are the values
        of a key that is there more than once. But ``title``, ``description`` and ``image_alt`` are joined to one line, and
        ``date`` and ``updated`` have only the first line that isn't empty. A key without a value has an empty text.
        Empty if there is no front matter.

    Example:
        >>> meta_of("Title: Green tea\n    and black\nTopics: Tea\n    Drinks\n\nHello\n")
        {'title': 'Green tea and black', 'topics': ['Tea', 'Drinks']}
    """
    header = "".join(takewhile(str.strip, io.StringIO(text, newline=None)))
    meta = _values_in(header)
    for key, value in meta.items():
        if isinstance(value, list) and len(value) == 1:
            meta[key] = value[0]
    for text in ("title", "description", "image_alt"):
        if text in meta:
            meta[text] = one_line(meta[text])
    for moment in ("date", "updated"):
        if isinstance(meta.get(moment), list):
            meta[moment] = next(filter(str.strip, meta[moment]), "")
    return meta


def _values_in(header) -> dict:
    r"""Read the lines of front matter as the Markdown library does.

    Only its first two steps are run. The others make HTML, which takes long for a long text with many unfinished links.

    Args:
        header: The front matter, or a text that has none.

    Returns:
        The keys in small letters, each with a list of its lines.

    Example:
        >>> _values_in("Title: Tea\nTopics: Tea\n    Drinks")
        {'title': ['Tea'], 'topics': ['Tea', 'Drinks']}
    """
    md, lines = converter("meta"), header.split("\n")
    for step in ("normalize_whitespace", "meta"):
        lines = md.preprocessors[step].run(lines)
    return md.Meta


def _read_header(path, encoding) -> str:
    """Read a file until its first empty line.

    Args:
        path: The file.
        encoding: Its encoding.

    Returns:
        The lines before the empty one, without a byte order mark. Empty if the first line is empty.

    Raises:
        OSError: If the file can't be read.
        UnicodeError: If the part that is read has another encoding.
    """
    lines = []
    with open(path, "r", encoding=encoding) as file:
        for line in file:
            if not line.strip():
                break
            lines.append(without_byte_order_mark(line))
    return "".join(lines)


def title_from_name(name) -> str:
    """Make a title from the name of a file or directory, for a page that has neither a title nor a heading.

    Args:
        name: The name, without directory and extension.

    Returns:
        The name with spaces for hyphens, and each word with a capital letter first and small letters after it.

    Example:
        >>> title_from_name("my-first-post")
        'My First Post'
    """
    return name.replace("-", " ").title()


def markdown_escape(value) -> str:
    r"""Make a text safe to put in Markdown, so that it is shown as it is written. It is a filter in templates.

    Without it, ``Arrays [part 1]`` breaks the link that it is the text of, and ``Using *args`` can become italic.

    Args:
        value: The text, or another value, which is made to text first.

    Returns:
        The text with ``&``, ``<`` and ``>`` as HTML has them, and a backslash before each letter that means something in
        Markdown.

    Example:
        >>> print(markdown_escape("Arrays [part 1] & *args"))
        Arrays \[part 1\] &amp; \*args
    """
    text = str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return re.sub(r"([\\`*_{}\[\]()#+\-.!])", r"\\\1", text)
