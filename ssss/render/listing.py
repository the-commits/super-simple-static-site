# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Lists of posts: which files are posts, what is said about each, and in what order they come."""

import os
from pathlib import Path

from ssss.common.application.variables import (
    application_default_blog_directory,
    application_default_data,
    application_default_encoding,
)
from ssss.common.md import parse_date, read_meta, sortable_moment, title_from_name
from ssss.render.engine import JinjaEngine
from ssss.render.pages import Converter, PageReader
from ssss.render.route import BlogRoute
from ssss.render.specification import Matching, Visible
from ssss.render.value import Url


def posts(searchpath, directory, route=BlogRoute(), names=None, encoding=application_default_encoding(),
          describe=None, heading_of=None) -> list[dict]:
    """List the posts in a directory of the source.

    Drafts and hidden files, whose names start with ``_`` or ``.``, aren't posts. Neither is the index page of the directory.

    Args:
        searchpath: The source directory.
        directory: The directory to list, counted from the source. An empty text or ``.`` is the source itself. Its
            subdirectories aren't searched.
        route: The ``Route`` that gives the addresses.
        names: The source files to choose from. ``None`` means every Markdown file in the source.
        encoding: The encoding of the files.
        describe: A function that takes a source file and gives its front matter. Without it, the front matter is read from
            the file.
        heading_of: A function that takes a source file and gives its heading. Pass the one of the site, so that no page is
            converted twice.

    Returns:
        The posts, sorted by ``newest_first``. Each is its front matter with ``title``, ``url`` and ``page_url``. The title is
        from the front matter, or else the first heading, or else the name of the file. ``url`` always ends with ``.html``, and
        ``page_url`` is the address to link to.

    Raises:
        FileNotFoundError: If there is no such directory.
        ValueError: If the directory is outside the source, or if a file has another encoding, as ``UnicodeError``.
    """
    searchpath = Path(os.path.normpath(searchpath))
    post_directory = _post_directory(searchpath, directory)

    describe = describe or (lambda name: read_meta(searchpath / name, encoding))
    heading_of = heading_of or Converter(PageReader(searchpath, encoding)).heading_of
    if names is None:
        names = filter(Matching(application_default_data()).is_satisfied_by, JinjaEngine(str(searchpath)).names())

    result = []
    for name in names:
        md_file = searchpath / name
        if md_file.parent == post_directory and _is_listed(md_file):
            meta = describe(name)
            title = meta.get("title") or heading_of(name) or title_from_name(md_file.stem)
            result.append(meta | _addresses(name, route) | {"title": title})
    return newest_first(result)


def newest_first(found) -> list[dict]:
    """Sort posts by date.

    Args:
        found: The posts. Each must have ``url``, and can have ``date``.

    Returns:
        The newest first. Posts from the same moment are sorted by address, and so are those without a date that can be read.
        The latter come last.

    Example:
        >>> found = [{"url": "/c"}, {"url": "/b", "date": "2026-01-01"}, {"url": "/a", "date": "2026-02-01"}]
        >>> [post["url"] for post in newest_first(found)]
        ['/a', '/b', '/c']
    """
    ordered = sorted(found, key=lambda post: post["url"])
    dated = sorted((p for p in ordered if parse_date(p.get("date"))), key=lambda p: sortable_moment(p["date"]), reverse=True)
    undated = [p for p in ordered if not parse_date(p.get("date"))]
    return dated + undated


def _post_directory(searchpath, directory) -> Path:
    """Find the directory to list, and refuse one that can't be listed.

    A site without a directory for its blog has no posts yet. A build makes that directory, but nothing else has to.

    Args:
        searchpath: The source directory, as a ``Path``.
        directory: The directory, counted from the source.

    Returns:
        The path of the directory.

    Raises:
        ValueError: If it is outside the source.
        FileNotFoundError: If there is no such directory, and it isn't the one of the blog.
    """
    post_directory = Path(os.path.normpath(searchpath / directory))
    if post_directory != searchpath and searchpath not in post_directory.parents:
        raise ValueError("posts() directory is outside the source directory: " + str(directory))
    if not post_directory.is_dir() and post_directory != searchpath / application_default_blog_directory():
        raise FileNotFoundError("posts() directory not found: " + str(post_directory))
    return post_directory


def _is_listed(file) -> bool:
    """Tell if a file can be a post.

    Only the name of the file is looked at. A directory that starts with ``_`` can be listed by one who asks for it.

    Args:
        file: The path of the file.

    Returns:
        False for an index page, a draft and a hidden file.
    """
    return file.stem != "index" and Visible().is_satisfied_by(file.name)


def _addresses(name, route) -> dict:
    """Find the addresses of a post.

    Args:
        name: The source file.
        route: The ``Route`` that decides where it is published.

    Returns:
        ``url``, which always ends with ``.html``, and ``page_url``, the address to link to. Feed readers know a post by its
        ``url``, so that one stays the same when the site gets clean addresses.
    """
    published = route.published(name)
    return {"url": Url(published).value(), "page_url": route.page_url(published)}
