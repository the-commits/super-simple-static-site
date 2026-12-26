# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""The first heading of a page, as text and as HTML."""

import re
from html import escape, unescape

COMMENT = r"<!--(?:(?!-->).)*-->"
FIRST_HEADING = re.compile(r"((?:\s|" + COMMENT + r")*)<h1>(.*?)</h1>\s*", re.DOTALL | re.IGNORECASE)
FIRST_HEADING_WITH_ID = re.compile(FIRST_HEADING.pattern.replace("<h1>", '<h1 id="([^">]*)">'), FIRST_HEADING.flags)
HEADING_FROM_MARKDOWN = re.compile(r"<h1>(.*?)</h1>", re.DOTALL)
TO_THE_LAST_END_FROM_MARKDOWN = re.compile(r".*</h1>", re.DOTALL)
ANY_OTHER_HEADING = re.compile(r"<h1(?:\s[^>]*)?>(.*?)</h1>", re.DOTALL | re.IGNORECASE)
TO_THE_LAST_END = re.compile(r".*</h1>", re.DOTALL | re.IGNORECASE)
HEADINGS = ((HEADING_FROM_MARKDOWN, TO_THE_LAST_END_FROM_MARKDOWN), (ANY_OTHER_HEADING, TO_THE_LAST_END))
TAG = re.compile(r"<[^>]+>")
LINE_BREAK = re.compile(r"\s*\n\s*")
WRITTEN_LINE_BREAK = re.compile(r"<br(?:[\s/][^>]*)?>", re.IGNORECASE)
HEADING_ID = re.compile(r'<h1\s[^>]*?\bid="([^">]*)"', re.IGNORECASE)
LINK = re.compile(r'<a\s[^>]*?\bhref="#([^">]*)"[^>]*>(?:(?!</a>).)*</a>', re.DOTALL | re.IGNORECASE)
ANY_HEADING = re.compile(r"<h1[\s>]", re.IGNORECASE)


def heading_text(content, can_link_to_itself=False) -> str:
    """Find the heading of a page, to use as a title.

    A heading without attributes, as Markdown makes them, is chosen before one with attributes, even if it comes later. One
    with attributes is often a logo. Headings in comments don't count.

    Args:
        content: The HTML of the page.
        can_link_to_itself: Whether to leave out a link from a heading to its own ``id``, since the site has an extension to
            Markdown that can write one. It is often a sign such as ``#``.

    Returns:
        The heading on one line, without tags. Empty if there is none.

    Example:
        >>> heading_text("<p>Hi</p><h1>Cats &amp; <em>dogs</em></h1>")
        'Cats & dogs'
        >>> heading_text('<h1 class="logo">Pets</h1><h1>Cats</h1>'), heading_text("<p>Hi</p>")
        ('Cats', '')
        >>> heading_text('<h1 id="cats">Cats<a href="#cats">#</a></h1>', can_link_to_itself=True)
        'Cats'
    """
    shown = re.sub(COMMENT, "", content, flags=re.DOTALL)
    for heading, to_the_last_end in HEADINGS:
        with_an_end = to_the_last_end.match(shown)
        found = with_an_end and heading.search(with_an_end.group())
        if found:
            text = _without_markup(_without_link_to_itself(found.group())) if can_link_to_itself else ""
            return text or _without_markup(found.group(1))
    return ""


def _without_link_to_itself(heading) -> str:
    """Remove the links from a heading to its own ``id``.

    Args:
        heading: The HTML of the heading, with its tags.

    Returns:
        The HTML without them.

    Example:
        >>> _without_link_to_itself('<h1 id="a">See <a href="/b">b</a> <a class="own" href="#a">#</a></h1>')
        '<h1 id="a">See <a href="/b">b</a> </h1>'
    """
    its_id = HEADING_ID.match(heading)
    if not its_id:
        return heading
    return LINK.sub(lambda link: "" if link.group(1) == its_id.group(1) else link.group(), heading)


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


def heading_apart(page, can_have_id=False) -> dict:
    """Take the heading from the rest of a page, so that a layout can put something between them.

    Args:
        page: The front matter, with the HTML of the page as ``content``.
        can_have_id: Whether a heading with only an ``id`` counts as one without attributes, since the site has an extension to
            Markdown that can write it.

    Returns:
        ``page_heading``, the HTML inside the heading, and ``content_without_heading``, the rest. Only a heading that comes
        first is taken away, with nothing but comments before it, and only one without attributes. If the page has no heading,
        its title is used, escaped. If it has one that stays in the text, ``page_heading`` is empty, so that it isn't shown
        twice. ``page_heading_id`` is the ``id`` that the heading had, or empty.

    Example:
        >>> heading_apart({"content": "<h1>Cats</h1><p>Hi</p>"})
        {'page_heading': 'Cats', 'page_heading_id': '', 'content_without_heading': '<p>Hi</p>'}
        >>> heading_apart({"content": "<p>Hi</p>", "title": "Cats & dogs"})
        {'page_heading': 'Cats &amp; dogs', 'page_heading_id': '', 'content_without_heading': '<p>Hi</p>'}
        >>> heading_apart({"content": "<p>Hi</p><h1>Cats</h1>", "title": "Pets"})["page_heading"]
        ''
    """
    content = page["content"]
    first = FIRST_HEADING.match(content)
    if first:
        comments, heading = first.groups()
        return _apart(heading, "", comments.lstrip() + content[first.end():])
    first = can_have_id and FIRST_HEADING_WITH_ID.match(content)
    if first:
        comments, its_id, heading = first.groups()
        return _apart(heading, its_id, comments.lstrip() + content[first.end():])
    has_heading = ANY_HEADING.search(re.sub(COMMENT, "", content, flags=re.DOTALL))
    return _apart("" if has_heading else escape(page.get("title") or ""), "", content)


def _apart(heading, its_id, rest) -> dict:
    """Name the parts of a page.

    Args:
        heading: The HTML inside the heading.
        its_id: The ``id`` of the heading.
        rest: The rest of the page.

    Returns:
        The parts by the names that layouts use.
    """
    return {"page_heading": heading, "page_heading_id": its_id, "content_without_heading": rest}
