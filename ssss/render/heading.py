# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""The first heading of a page, as text and as HTML."""

import re
from html import escape, unescape

COMMENT = r"<!--(?:(?!-->).)*-->"
FIRST_HEADING = re.compile(r"((?:\s|" + COMMENT + r")*)<h1>(.*?)</h1>\s*", re.DOTALL | re.IGNORECASE)
HEADING_FROM_MARKDOWN = re.compile(r"<h1>(.*?)</h1>", re.DOTALL)
TO_THE_LAST_END_FROM_MARKDOWN = re.compile(r".*</h1>", re.DOTALL)
ANY_OTHER_HEADING = re.compile(r"<h1(?:\s[^>]*)?>(.*?)</h1>", re.DOTALL | re.IGNORECASE)
TO_THE_LAST_END = re.compile(r".*</h1>", re.DOTALL | re.IGNORECASE)
HEADINGS = ((HEADING_FROM_MARKDOWN, TO_THE_LAST_END_FROM_MARKDOWN), (ANY_OTHER_HEADING, TO_THE_LAST_END))
TAG = re.compile(r"<[^>]+>")
LINE_BREAK = re.compile(r"\s*\n\s*")
WRITTEN_LINE_BREAK = re.compile(r"<br(?:[\s/][^>]*)?>", re.IGNORECASE)
ANY_HEADING = re.compile(r"<h1[\s>]", re.IGNORECASE)


def heading_text(content) -> str:
    """Find the heading of a page, to use as a title.

    A heading without attributes, as Markdown makes them, is chosen before one with attributes, even if it comes later. One
    with attributes is often a logo. Headings in comments don't count.

    Args:
        content: The HTML of the page.

    Returns:
        The heading on one line, without tags. Empty if there is none.

    Example:
        >>> heading_text("<p>Hi</p><h1>Cats &amp; <em>dogs</em></h1>")
        'Cats & dogs'
        >>> heading_text('<h1 class="logo">Pets</h1><h1>Cats</h1>'), heading_text("<p>Hi</p>")
        ('Cats', '')
    """
    shown = re.sub(COMMENT, "", content, flags=re.DOTALL)
    for heading, to_the_last_end in HEADINGS:
        with_an_end = to_the_last_end.match(shown)
        found = with_an_end and heading.search(with_an_end.group())
        if found:
            return _without_markup(found.group(1))
    return ""


def _without_markup(heading) -> str:
    """Make plain text of the HTML in a heading.

    Args:
        heading: What is between the tags of the heading.

    Returns:
        The text on one line. A line break becomes a space.

    Example:
        >>> _without_markup("Cats<br>&amp; <b>dogs</b>")
        'Cats & dogs'
    """
    text = TAG.sub("", WRITTEN_LINE_BREAK.sub("\n", heading))
    return unescape(LINE_BREAK.sub(" ", text)).strip()


def heading_apart(page) -> dict:
    """Take the heading from the rest of a page, so that a layout can put something between them.

    Args:
        page: The front matter, with the HTML of the page as ``content``.

    Returns:
        ``page_heading``, the HTML inside the heading, and ``content_without_heading``, the rest. Only a heading that comes
        first is taken away, with nothing but comments before it, and only one without attributes. If the page has no heading,
        its title is used, escaped. If it has one that stays in the text, ``page_heading`` is empty, so that it isn't shown
        twice.

    Example:
        >>> heading_apart({"content": "<h1>Cats</h1><p>Hi</p>"})
        {'page_heading': 'Cats', 'content_without_heading': '<p>Hi</p>'}
        >>> heading_apart({"content": "<p>Hi</p>", "title": "Cats & dogs"})
        {'page_heading': 'Cats &amp; dogs', 'content_without_heading': '<p>Hi</p>'}
        >>> heading_apart({"content": "<p>Hi</p><h1>Cats</h1>", "title": "Pets"})["page_heading"]
        ''
    """
    content = page["content"]
    first = FIRST_HEADING.match(content)
    if first:
        comments, heading = first.groups()
        return {"page_heading": heading, "content_without_heading": comments.lstrip() + content[first.end():]}
    has_heading = ANY_HEADING.search(re.sub(COMMENT, "", content, flags=re.DOTALL))
    return {"page_heading": "" if has_heading else escape(page.get("title") or ""), "content_without_heading": content}
