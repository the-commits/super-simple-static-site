# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Turn the documents of the repository into pages of a site."""

import re

FIRST_PARAGRAPH = re.compile(r"\A\s*(?!```)([^#|\s-].*?)(?:\n\s*\n|\Z)", re.DOTALL)
CODE = re.compile(r"(^```.*?^```|`[^`\n]+`)", re.DOTALL | re.MULTILINE)
LINK_TEXT = re.compile(r"\[([^\]]*)\]\([^)]*\)")


def page_of(document, repository) -> str:
    """Make a page of a document. What is above its heading, such as badges, is left out.

    Args:
        document: The text of the document.
        repository: The address of the repository.

    Returns:
        The source of the page.

    Raises:
        ValueError: If the document has no heading.
    """
    title, text = _title_and_text(document)
    return page(title, _summary(text), "# " + title + "\n" + _with_links_of_the_site(text, repository))


def page(title, description, text, package="") -> str:
    r"""Put a page together.

    Args:
        title: Its title.
        description: What it is about, in one line.
        text: The text, as Markdown.
        package: Where a module belongs in the menu of the reference. Only for the page of a module.

    Returns:
        The source of the page, where nothing in the text is run as Jinja.

    Example:
        >>> page("A", "About a", "Text")
        'Title: A\nDescription: About a\n\nText\n'
    """
    belongs = "\nPackage: " + package if package else ""
    return "Title: " + title + "\nDescription: " + description + belongs + "\n\n" + _as_text(text) + "\n"


def as_plain(markdown) -> str:
    """Remove the signs of code and emphasis, for places that show them as they are.

    Args:
        markdown: A short text.

    Returns:
        The words, with one space between them.

    Example:
        >>> as_plain("Find ``x`` and *y*.")
        'Find x and y.'
    """
    return " ".join(re.sub(r"[`*]", "", markdown).split())


def _as_text(jinja) -> str:
    """Let what looks like Jinja be shown as it is written.

    Args:
        jinja: Text that may have the signs that start a tag.

    Returns:
        The text, where each such sign is written by Jinja itself.

    Example:
        >>> _as_text("{% if %}")
        "{{ '{%' }} if %}"
    """
    return re.sub(r"\{[{%#]", lambda tag: "{{ '" + tag.group() + "' }}", jinja)


def _title_and_text(document) -> tuple[str, str]:
    """Divide a document at its heading.

    Args:
        document: The text of the document.

    Returns:
        The heading, and all that comes after it.

    Raises:
        ValueError: If there is no heading.
    """
    heading = re.search(r"^# (.+)$", document, re.MULTILINE)
    if not heading:
        raise ValueError("a document needs a heading")
    return heading.group(1), document[heading.end():]


def _summary(text) -> str:
    """Find what a document is about.

    Args:
        text: The document, without its heading.

    Returns:
        The first sentence of the first paragraph, as plain text. Empty if the document starts with something else.

    Example:
        >>> _summary("The [guide](a.md) to ``x``. More.")
        'The guide to x'
    """
    paragraph = FIRST_PARAGRAPH.match(text)
    words = LINK_TEXT.sub(r"\1", paragraph.group(1)) if paragraph else ""
    return re.split(r"(?<=[.:]) ", as_plain(words))[0].rstrip(":.")


def _with_links_of_the_site(text, repository) -> str:
    """Let links between documents lead to pages of the site, and other links to the repository. Code is left as it is.

    Args:
        text: The document.
        repository: The address of the repository.

    Returns:
        The document with the new links.
    """
    published = re.escape(repository + "/blob/main/docs/")
    to_a_page = re.compile(r"\]\((?:" + published + r")?([\w-]+)\.md(#[^)]*)?\)")
    parts = CODE.split(text)
    parts[::2] = [re.sub(r"\]\(\.\./", "](" + repository + "/blob/main/", to_a_page.sub(r"](/docs/\1.html\2)", part))
                  for part in parts[::2]]
    return "".join(parts)
