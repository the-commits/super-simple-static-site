# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""The links and the anchors of built pages."""

import html
import re
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

TAG_WITH_A_LINK = re.compile(r"<(?:a|link|script|img)\b[^>]*>")
LINK = re.compile(r'\b(href|src)="([^"]*)"')
HEADING = re.compile(r"<h([2-6])>(.*?)</h\1>", re.DOTALL)


def in_directory(page, directory) -> str:
    """Move the links of a page, for a site that isn't at the root of its host.

    Args:
        page: The page as HTML.
        directory: Where the site is, such as ``/project``.

    Returns:
        The page, where links that start with ``/`` start with the directory.

    Example:
        >>> in_directory('<a href="/docs/">', "/project")
        '<a href="/project/docs/">'
    """
    def moved(tag):
        """Move the links of one tag.

        Args:
            tag: The tag, as found in the page.

        Returns:
            The tag with its new links.
        """
        return re.sub(r'\b(href|src)="/(?!/)', lambda link: link.group(1) + '="' + directory + "/", tag.group())
    return TAG_WITH_A_LINK.sub(moved, page)


def with_anchors(page) -> str:
    """Give the headings names to link to, the same as on GitHub.

    Args:
        page: The page as HTML.

    Returns:
        The page, where headings without attributes, from the second level, have an ``id``.
    """
    seen = {}

    def named(heading):
        """Give one heading its name.

        Args:
            heading: The heading, as found in the page.

        Returns:
            The heading with an ``id``, and a number in it if the page already has that name.
        """
        level, text = heading.groups()
        name = first = _anchor(text)
        while name in seen:
            seen[first] += 1
            name = first + "-" + str(seen[first])
        seen[name] = 0
        return "<h" + level + ' id="' + name + '">' + text + "</h" + level + ">"
    return HEADING.sub(named, page)


def broken_links(root, address) -> list[str]:
    """Follow every link that leads to the site itself.

    Args:
        root: The built site.
        address: Where it will be published.

    Returns:
        The page and the link, for each link to a page or an anchor that isn't there.
    """
    pages = {path.relative_to(root).as_posix(): path.read_text(encoding="utf-8") for path in Path(root).rglob("*.html")}
    return [name + ": " + link for name, page in pages.items() for link in _links(page)
            if not _leads_somewhere(urljoin(address + "/" + name, link), root, address)]


def _links(page) -> list[str]:
    """Find the links of a page.

    Args:
        page: The page as HTML.

    Returns:
        The addresses, also those of scripts, stylesheets and images.
    """
    return [html.unescape(link) for tag in TAG_WITH_A_LINK.findall(page) for _, link in LINK.findall(tag)]


def _leads_somewhere(link, root, address) -> bool:
    """Tell if a link can be followed.

    Args:
        link: The full address.
        root: The built site.
        address: Where the site will be published.

    Returns:
        True if the file and the anchor are there, and for links to other hosts, which aren't followed.
    """
    host = "{0.scheme}://{0.netloc}".format(urlsplit(address))
    if not link.startswith(host):
        return True
    if not link.startswith(address + "/"):
        return False
    path, _, anchor = link[len(address) + 1:].partition("#")
    file = Path(root, unquote(path) + ("index.html" if path.endswith("/") or not path else ""))
    return file.is_file() and (not anchor or ' id="' + anchor + '"' in file.read_text(encoding="utf-8"))


def _anchor(heading) -> str:
    """Name a heading as GitHub does.

    Args:
        heading: The text of the heading, as HTML.

    Returns:
        The name, in small letters, with ``-`` for spaces.

    Example:
        >>> _anchor("What it <em>is</em>, and isn't")
        'what-it-is-and-isnt'
    """
    words = html.unescape(re.sub(r"<[^>]+>", "", heading)).strip().lower()
    return re.sub(r"[^\w\- ]", "", words).replace(" ", "-")
