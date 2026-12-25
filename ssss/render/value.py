# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""The names of a page: its file in the source, the file it becomes, and its addresses.

All of them are made here, so that a page has the same address everywhere.
"""

from pathlib import Path
from urllib.parse import quote

from ssss.common.application.variables import application_default_output_extension
from ssss.render.contract import Value


class Name(Value):
    """The path of a file, with ``/`` between directories on every system."""

    def __init__(self, name):
        """Hold a path.

        Args:
            name: The path, as text, as a ``Path``, or as anything else that ``Path`` takes.
        """
        super().__init__()
        self.__name = Path(name)

    def value(self):
        """Give the path.

        Returns:
            The path as text.

        Example:
            >>> Name("blog//first.md").value()
            'blog/first.md'
        """
        return self.__name.as_posix()

    def with_extension(self, extension):
        """Give the path with another extension.

        Args:
            extension: The new extension, with its dot. An empty text removes the old one.

        Returns:
            The path as text. Only what follows the last dot is replaced.

        Raises:
            ValueError: If the path has no file name, such as an empty text.

        Example:
            >>> Name("v1.2.md").with_extension(".html"), Name("v1.2.md").with_extension("")
            ('v1.2.html', 'v1.2')
        """
        return self.__name.with_suffix(extension).as_posix()


class OutputName(Name):
    """The file that a page becomes."""

    def value(self):
        """Give the path of the built page.

        Returns:
            The path with ``.html``.

        Example:
            >>> OutputName("blog/first.md").value()
            'blog/first.html'
        """
        return self.with_extension(application_default_output_extension())


class Url(OutputName):
    """The address of the file that a page becomes. It stays the same whether the site has clean addresses or not.

    To link to a page, use ``Route.page_url`` instead.
    """

    def value(self):
        """Give the address of the built file.

        Returns:
            The address from the root of the site, with ``.html``.

        Example:
            >>> Url("blog/index.md").value()
            '/blog/index.html'
        """
        return _address(super().value())


class MarkdownName(Name):
    """The file that the Markdown copy of a page is written to."""

    def value(self):
        """Give the path of the copy.

        Returns:
            The path with ``.md``.

        Example:
            >>> MarkdownName("blog/first.html").value()
            'blog/first.md'
        """
        return self.with_extension(".md")


class MarkdownUrl(MarkdownName):
    """The address of the Markdown copy of a page."""

    def value(self):
        """Give the address of the copy.

        Returns:
            The address from the root of the site, with ``.md``.

        Example:
            >>> MarkdownUrl("blog/first.html").value()
            '/blog/first.md'
        """
        return _address(super().value())


class PageUrl(Name):
    """The address to link to, for a site without clean addresses.

    Attributes:
        EXTENSION: What the addresses end with.
    """

    EXTENSION = application_default_output_extension()

    def value(self):
        """Give the address of the page.

        Returns:
            The address from the root of the site. An index page has the address of its directory, with a slash last.

        Example:
            >>> PageUrl("blog/first.md").value(), PageUrl("blog/index.md").value(), PageUrl("index.md").value()
            ('/blog/first.html', '/blog/', '/')
        """
        address, index = _address(self.with_extension(self.EXTENSION)), "index" + self.EXTENSION
        return address.removesuffix(index) if address.endswith("/" + index) else address


class CleanPageUrl(PageUrl):
    """The address to link to, for a site with ``clean_urls``. It has no extension.

    Example:
        >>> CleanPageUrl("blog/first.md").value(), CleanPageUrl("blog/index.md").value()
        ('/blog/first', '/blog/')
    """

    EXTENSION = ""


def _address(path) -> str:
    """Make an address of a path.

    Args:
        path: The path in the built site, as text.

    Returns:
        The address, with a slash first. Characters that have a meaning in addresses, and letters outside ASCII, are encoded.

    Example:
        >>> _address("what? #1/å.html")
        '/what%3F%20%231/%C3%A5.html'
    """
    return "/" + quote(path, errors="surrogateescape")
