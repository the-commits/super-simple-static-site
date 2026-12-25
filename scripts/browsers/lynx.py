# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Check pages in Lynx, a browser that only shows text."""

import html
import re
import subprocess


def read_text(binary, url) -> str:
    """Open a page and take the text that is shown.

    Args:
        binary: The program, as a name or a path.
        url: The full address of the page.

    Returns:
        The text, with the line breaks that the browser makes.

    Raises:
        OSError: If the program isn't installed.
        subprocess.CalledProcessError: If it fails.
    """
    command = [binary, "-dump", "-nolist", "-display_charset=UTF-8", url]
    return subprocess.run(command, capture_output=True, encoding="utf-8", check=True).stdout


def heading(page) -> str:
    """Find the first heading of a page.

    Args:
        page: The HTML of the page.

    Returns:
        The heading without tags, with its spaces and line breaks. Empty if there is none.

    Example:
        >>> heading('<h1 id="a">Tom &amp; <em>Jerry</em></h1>'), heading("<p>Hi</p>")
        ('Tom & Jerry', '')
    """
    found = re.search(r"<h1\b[^>]*>(.*?)</h1>", page, re.DOTALL)
    return html.unescape(re.sub(r"<[^>]*>", "", found.group(1))) if found else ""


def shows(text, words) -> bool:
    r"""Tell if some words are in a text, however the lines are broken.

    Args:
        text: The text that the browser shows.
        words: The words, in their order.

    Returns:
        True if they are there. False if there are no words, since a page without a heading is wrong too.

    Example:
        >>> shows("Tom and\n   Jerry are here", "Tom and Jerry"), shows("Tom", "Jerry"), shows("Tom", "")
        (True, False, False)
    """
    return bool(words.split()) and " ".join(words.split()) in " ".join(text.split())
