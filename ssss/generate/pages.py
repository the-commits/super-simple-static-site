# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""The pages of a built site, as the sitemap, the feed and ``llms.txt`` need them.

The pages are found by listing the built files. So a page counts whatever it was made from, and drafts can't slip in.
"""

from pathlib import PurePosixPath

from ssss.common.fs.directory import files_of_build
from ssss.common.md import iso_moment_with_offset, one_line, title_from_name
from ssss.render import MarkdownName, MarkdownUrl, Url
from ssss.render.heading import heading_text
from ssss.render.topics import topic_titles

INDEX = "index.html"


def built_pages(outpath, route, encoding, copies, site_description, meta_of_built, heading_of=heading_text) -> list[dict]:
    """Describe every page of a built site.

    Args:
        outpath: Where the site is built.
        route: The ``Route`` that gives the address to link to.
        encoding: The encoding of the built pages.
        copies: The paths of the Markdown copies that were written, as text.
        site_description: What to say about a page that has no description.
        meta_of_built: A function that takes the path of a built page and gives its front matter, as ``Site.meta_of_built``.
        heading_of: A function that takes the HTML of a page and gives its heading as text.

    Returns:
        A dict for each page, sorted by path, with these names:

        - ``file``: The path in the built site.
        - ``url``: The address, always with ``.html``.
        - ``page_url``: The address to link to.
        - ``markdown_url``: The address of the Markdown copy, or ``None``.
        - ``title``: From the front matter, or else the heading, or else the name of the file.
        - ``description``, ``date``, ``updated``, ``topics``: What the page says. A date that it doesn't have is ``None`` or
          empty.
        - ``lastmod``, ``changefreq``, ``priority``: What the sitemap says.
        - ``content``: The whole HTML.

    Raises:
        OSError: If a page can't be read.
        UnicodeError: If a page has another encoding.
    """
    pages = []
    for html_file in sorted(files_of_build(outpath, "*.html")):
        file = html_file.relative_to(outpath)
        content = html_file.read_text(encoding=encoding)
        about = _about(meta_of_built(file.as_posix()), file, heading_of(content), site_description)
        pages.append(_addresses(file, route, copies) | about | {"content": content})
    return pages


def is_post(page, blog_url) -> bool:
    """Tell if a page belongs in the feed.

    Args:
        page: The page, with ``file`` and ``date``.
        blog_url: The address of the blog, with a slash first.

    Returns:
        True if it has a date, wherever it is, or if it is directly in the blog. The index page of the blog only counts if it
        has a date.

    Example:
        >>> [is_post({"file": file, "date": None}, "/blog") for file in ("blog/tea.html", "blog/index.html", "about.html")]
        [True, False, False]
        >>> is_post({"file": "about.html", "date": "2026-01-02"}, "/blog")
        True
    """
    file = PurePosixPath("/", page["file"])
    return bool(page["date"]) or (file.parent == PurePosixPath(blog_url) and file.name != INDEX)


def _addresses(file, route, copies) -> dict:
    """Find where a page is, and where its Markdown copy is.

    Args:
        file: The path in the built site, as a ``Path``.
        route: The ``Route``.
        copies: The paths of the Markdown copies.

    Returns:
        ``file``, ``url``, ``markdown_url`` and ``page_url``, as in ``built_pages``.
    """
    return {
        "file": file.as_posix(),
        "url": Url(file).value(),
        "markdown_url": MarkdownUrl(file).value() if MarkdownName(file).value() in copies else None,
        "page_url": route.page_url(file),
    }


def _about(own_meta, file, heading, site_description) -> dict:
    """Collect what is said about a page.

    Args:
        own_meta: Its front matter. A value on several lines may be a list.
        file: The path in the built site, as a ``Path``.
        heading: Its heading as text. Empty if it has none.
        site_description: What to say if the front matter has no description. One that is there but empty stays empty.

    Returns:
        The title, the description, the topics, the dates, and what the sitemap says, as in ``built_pages``. Unless the page
        says something else, ``priority`` is ``1.0`` for the start page and ``0.5`` for all others.
    """
    meta = {key: one_line(value) for key, value in own_meta.items()}
    return {
        "topics": topic_titles(own_meta.get("topics")),
        "title": meta.get("title") or heading or title_from_name(file.stem),
        "description": meta.get("description", site_description),
        "date": meta.get("date"),
        "updated": meta.get("updated"),
        "lastmod": iso_moment_with_offset(meta.get("updated")),
        "changefreq": meta.get("changefreq") or "monthly",
        "priority": meta.get("priority") or ("1.0" if file.as_posix() == INDEX else "0.5"),
    }
