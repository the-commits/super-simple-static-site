# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Links to stylesheets: which ones the built pages need, so that the shared ones are only written when they are used.

It is better to find too many links than too few. One too many writes a file that nobody needs. One too few gives a page
without its looks.
"""

import posixpath
import re

from ssss.common.application.variables import application_default_output_extension
from ssss.common.fs.directory import files_of_build

MARKUP = re.compile(r"<(style|script)\b.*?</\1>|<[^<>]+>", re.DOTALL | re.IGNORECASE)
STYLESHEET_ADDRESS = re.compile(r"""["'(=]\s*([^"'()\s<>=]+\.css)(?=["')\s>?#])""")


def stylesheets_linked_from_page(html, directory) -> set[str]:
    """Find the stylesheets that a page links to, in its tags, styles and scripts.

    Args:
        html: The page.
        directory: The directory of the page in the built site. ``.`` for the root.

    Returns:
        The addresses, both as written and counted from the root of the site. They end with ``.css``, so what follows it, such
        as ``?v=1``, is left out. Text between the tags isn't searched.

    Example:
        >>> sorted(stylesheets_linked_from_page('<link href="../a.css?v=1"><p>"b.css"</p>', "blog"))
        ['../a.css', 'a.css']
    """
    return stylesheets_linked_from_stylesheet(" ".join(found.group() for found in MARKUP.finditer(html)), directory)


def stylesheets_linked_from_stylesheet(css, directory) -> set[str]:
    """Find the stylesheets that a stylesheet imports.

    Args:
        css: The stylesheet, or any text with addresses in quotes, in parentheses or after an equals sign.
        directory: The directory of the stylesheet in the built site. ``.`` for the root.

    Returns:
        The addresses, both as written and counted from the root of the site.

    Example:
        >>> sorted(stylesheets_linked_from_stylesheet("@import url(b.css);", "static/css"))
        ['b.css', 'static/css/b.css']
    """
    addresses = set(STYLESHEET_ADDRESS.findall(css))
    return addresses | {posixpath.normpath(posixpath.join(directory, address)) for address in addresses}


def stylesheets_linked_from_build(directory, encoding) -> set[str]:
    """Find every stylesheet that a built site links to.

    Args:
        directory: Where the site is built.
        encoding: Its encoding. Bytes that aren't correct in it don't stop the search.

    Returns:
        The addresses in all pages and stylesheets, both as written and counted from the root of the site.
    """
    return _linked_from(directory, "*" + application_default_output_extension(), stylesheets_linked_from_page, encoding) \
        | _linked_from(directory, "*.css", stylesheets_linked_from_stylesheet, encoding)


def _linked_from(directory, files, find, encoding) -> set[str]:
    """Collect the links of all files of one kind.

    Args:
        directory: Where the site is built.
        files: What the names of the files are like, such as ``*.css``.
        find: The function that finds the links in the text of a file, given its directory too.
        encoding: The encoding of the files.

    Returns:
        The addresses that were found.
    """
    return {link for file in files_of_build(directory, files)
            for link in find(file.read_text(encoding=encoding, errors="replace"),
                             file.relative_to(directory).parent.as_posix())}


def is_linked(name, links) -> bool:
    """Tell if any link leads to a file.

    Args:
        name: The path of the file in the built site.
        links: The addresses that were found.

    Returns:
        True if an address ends with the whole path. What comes before it can be a host, so a file on another site with the
        same path counts too.

    Example:
        >>> is_linked("css/a.css", {"https://example.com/css/a.css"}), is_linked("a.css", {"extra-a.css"})
        (True, False)
    """
    return any(("/" + link).endswith("/" + name) for link in links)
