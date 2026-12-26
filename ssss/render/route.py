# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Where pages are published: at their place in the source, except for the blog, which can have an address of its own."""

import re
from functools import lru_cache
from pathlib import PurePosixPath

from ssss.common.application.variables import application_default_blog_directory, application_default_blog_url
from ssss.render.contract import Route
from ssss.render.value import CleanPageUrl, Name, PageUrl


class BlogRoute(Route):
    """The ``Route`` of ssss. It publishes the directory of the blog at ``blog_url``."""

    def __init__(self, url=application_default_blog_url(), clean_urls=False):
        """Choose the addresses.

        Args:
            url: The setting ``blog_url``, such as ``/news/articles``. Slashes at the ends don't matter.
            clean_urls: Whether the addresses of pages leave out ``.html``.

        Raises:
            ValueError: If the address isn't a path below the root of the site.

        Example:
            >>> BlogRoute("/news").published("blog/first.md"), BlogRoute("/news").page_url("news/first.md")
            ('news/first.md', '/news/first.html')
        """
        super().__init__()
        self.__directory = PurePosixPath(application_default_blog_directory())
        self.__target = _path(url)
        self.__page_url = CleanPageUrl if clean_urls else PageUrl

    def url(self):
        """Give the address of the blog.

        Returns:
            The path, with a slash first and none last.

        Example:
            >>> BlogRoute("news/").url()
            '/news'
        """
        return "/" + self.__target.as_posix()

    def published(self, name):
        """Find where a source file is published.

        Args:
            name: The path of the file, counted from the source.

        Returns:
            The path in the built site, with the extension of the source file. Only files in the directory of the blog are
            moved.
        """
        return _moved(name, self.__directory, self.__target)

    def page_url(self, published):
        """Find the address to link to.

        Args:
            published: The path from ``published``, or that of the built file. The extension doesn't matter.

        Returns:
            The address from the root of the site. An index page has the address of its directory, with a slash last.

        Example:
            >>> BlogRoute().page_url("blog/index.md"), BlogRoute(clean_urls=True).page_url("blog/first.md")
            ('/blog/', '/blog/first')
        """
        return self.__page_url(published).value()


def _path(url) -> PurePosixPath:
    """Read the setting ``blog_url``.

    Args:
        url: What is written. A number is read as text.

    Returns:
        The path, counted from the root of the site.

    Raises:
        ValueError: If it is empty, is the root itself, leads upwards with ``..``, or has something else in it than letters,
            digits and ``_ . ~ / -``.
    """
    path = PurePosixPath(str(url).strip("/"))
    if not path.parts or ".." in path.parts or not re.fullmatch(r"[\w.~/-]+", str(url)):
        raise ValueError("blog_url must be a path like " + application_default_blog_url() + ": " + str(url))
    return path


@lru_cache(maxsize=None)
def _moved(name, origin, destination) -> str:
    """Move a path from one directory to another. The answers are remembered, since each page is asked for many times.

    Args:
        name: The path.
        origin: The directory to move from.
        destination: The directory to move to.

    Returns:
        The new path, as text. A path outside ``origin`` stays the same.

    Example:
        >>> _moved("blog/a.md", PurePosixPath("blog"), PurePosixPath("news"))
        'news/a.md'
        >>> _moved("a.md", PurePosixPath("blog"), PurePosixPath("news"))
        'a.md'
    """
    path = PurePosixPath(Name(name).value())
    return (destination / path.relative_to(origin) if origin in path.parents else path).as_posix()
