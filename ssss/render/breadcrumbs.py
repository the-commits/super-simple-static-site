# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

from pathlib import PurePosixPath

import yaml

from ssss.common.md import title_from_name
from ssss.render.value import OutputName

INDEX = OutputName("index").value()


def breadcrumbs(site, name, page) -> list[dict]:
    """The way from the front page to a page, itself included, as ``title`` and ``url``.

    Empty for the front page, and when neither the page nor the site asks for it; the page has the last word. A directory
    without an index page is left out, because there is nothing to link to.
    """
    built = PurePosixPath(OutputName(site.route.published(name)).value())
    front, *indexes = (directory / INDEX for directory in reversed(built.parents))
    if not _wanted(site, name, page) or built == front:
        return []
    above = [index for index in indexes if index != built and index.as_posix() in site.built]
    return [_crumb(site, front, site.variables)] \
        + [_crumb(site, index, site.meta(site.built[index.as_posix()])) for index in above] \
        + [_crumb(site, built, page)]


def _crumb(site, built, meta) -> dict:
    title = meta.get("title") or _title_from(built, site.encoding)
    return {"title": " ".join(title) if isinstance(title, list) else str(title), "url": site.route.page_url(built)}


def _title_from(built, encoding) -> str:
    """The name as a title. Unlike an address, a title can only have characters that the page can show."""
    title = title_from_name(built.parent.name if built.name == INDEX else built.stem)
    return title.encode(encoding, "replace").decode(encoding) or "/"


def _wanted(site, name, page) -> bool:
    chosen = _chosen(page.get("breadcrumbs"), name)
    return bool(_chosen(site.variables.get("breadcrumbs"), "the site's settings") if chosen is None else chosen)


def _chosen(value, place):
    """Yes, no, or None when nothing is said. Front matter is text, so it is read the way ssss.yml is."""
    try:
        chosen = yaml.safe_load(value) if isinstance(value, str) else value
    except yaml.YAMLError:
        chosen = value
    if chosen is not None and not isinstance(chosen, bool):
        raise ValueError("breadcrumbs must be yes or no in " + place + ": " + str(value))
    return chosen
