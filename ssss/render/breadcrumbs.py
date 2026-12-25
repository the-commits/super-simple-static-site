# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Breadcrumbs: the links from the front page down to a page."""

from pathlib import PurePosixPath

from ssss.common.md import one_line, title_from_name, yaml_value
from ssss.render.value import OutputName

INDEX = OutputName("index").value()


def breadcrumbs(site, name, page) -> list[dict]:
    """List the pages that lead to a page, for its breadcrumbs.

    A directory that has no index page is left out, since a link to it would lead nowhere.

    Args:
        site: The ``Site``.
        name: The source file of the page.
        page: Its front matter. ``breadcrumbs`` there wins over the setting of the site.

    Returns:
        A dict with ``title`` and ``url`` for each page, from the front page to the page itself. Empty for the front page, and
        when breadcrumbs are off, as they are until someone turns them on. The titles aren't escaped.

    Raises:
        ValueError: If the page or the site says something else than yes or no.
    """
    built = PurePosixPath(OutputName(site.route.published(name)).value())
    front, *indexes = (directory / INDEX for directory in reversed(built.parents))
    if not _wanted(site, name, page) or built == front:
        return []
    above = [index for index in indexes if index != built and index.as_posix() in site.built]
    return [_crumb(site, front, site.variables.get("title"))] \
        + [_crumb(site, index, _title_of(site, site.built[index.as_posix()])) for index in above] \
        + [_crumb(site, built, _title_of(site, name))]


def _title_of(site, name) -> object:
    """Find what a page calls itself.

    Args:
        site: The ``Site``.
        name: The source file of the page.

    Returns:
        The title in its front matter, or else its first heading. Empty if it has none.
    """
    return site.meta(name).get("title") or site.heading_of(name)


def _crumb(site, built, title) -> dict:
    """Describe one page of the breadcrumbs.

    Args:
        site: The ``Site``.
        built: The path of the built page.
        title: Its title. If it is empty, the name of the file or directory is used.

    Returns:
        The ``title`` as one line, and the ``url`` to link to.
    """
    return {"title": str(one_line(title or _title_from(built, site.encoding))), "url": site.route.page_url(built)}


def _title_from(built, encoding) -> str:
    """Make a title from the path of a built page.

    Args:
        built: The path. An index page is called what its directory is called.
        encoding: The encoding of the site. A letter that it lacks becomes ``?``, so that a name can't stop the build.

    Returns:
        The title, or ``/`` for the front page.

    Example:
        >>> _title_from(PurePosixPath("docs/first-steps.html"), "utf-8")
        'First Steps'
        >>> _title_from(PurePosixPath("docs/index.html"), "utf-8")
        'Docs'
        >>> _title_from(PurePosixPath("index.html"), "utf-8")
        '/'
    """
    title = title_from_name(built.parent.name if built.name == INDEX else built.stem)
    return title.encode(encoding, "replace").decode(encoding) or "/"


def _wanted(site, name, page) -> bool:
    """Tell if a page shall have breadcrumbs.

    Args:
        site: The ``Site``, whose setting is used when the page says nothing.
        name: The source file of the page, for the error message.
        page: Its front matter.

    Returns:
        True if the page says yes, or if it says nothing and the site says yes.

    Raises:
        ValueError: If the one that is asked says something else than yes or no.
    """
    chosen = _chosen(page.get("breadcrumbs"), name)
    return bool(_chosen(site.variables.get("breadcrumbs"), "the site's settings") if chosen is None else chosen)


def _chosen(value, place) -> bool | None:
    """Read a choice between yes and no.

    Args:
        value: What is written. It can be a text such as ``yes``, or a value that is already read.
        place: Where it is written, for the error message.

    Returns:
        The choice, or ``None`` if nothing is written.

    Raises:
        ValueError: If it is something else than yes or no.

    Example:
        >>> _chosen("yes", "a.md"), _chosen(False, "a.md"), _chosen("", "a.md")
        (True, False, None)
    """
    chosen = yaml_value(value)
    if chosen is not None and not isinstance(chosen, bool):
        raise ValueError("breadcrumbs must be yes or no in " + place + ": " + str(value))
    return chosen
