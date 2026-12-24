# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

from pathlib import PurePosixPath

from ssss.common.md import one_line, title_from_name, yaml_value
from ssss.render.value import OutputName

INDEX = OutputName("index").value()


def breadcrumbs(site, name, page) -> list[dict]:
    built = PurePosixPath(OutputName(site.route.published(name)).value())
    front, *indexes = (directory / INDEX for directory in reversed(built.parents))
    if not _wanted(site, name, page) or built == front:
        return []
    above = [index for index in indexes if index != built and index.as_posix() in site.built]
    return [_crumb(site, front, site.variables.get("title"))] \
        + [_crumb(site, index, _title_of(site, site.built[index.as_posix()])) for index in above] \
        + [_crumb(site, built, _title_of(site, name))]


def _title_of(site, name) -> object:
    return site.meta(name).get("title") or site.heading_of(name)


def _crumb(site, built, title) -> dict:
    return {"title": str(one_line(title or _title_from(built, site.encoding))), "url": site.route.page_url(built)}


def _title_from(built, encoding) -> str:
    title = title_from_name(built.parent.name if built.name == INDEX else built.stem)
    return title.encode(encoding, "replace").decode(encoding) or "/"


def _wanted(site, name, page) -> bool:
    chosen = _chosen(page.get("breadcrumbs"), name)
    return bool(_chosen(site.variables.get("breadcrumbs"), "the site's settings") if chosen is None else chosen)


def _chosen(value, place) -> bool | None:
    chosen = yaml_value(value)
    if chosen is not None and not isinstance(chosen, bool):
        raise ValueError("breadcrumbs must be yes or no in " + place + ": " + str(value))
    return chosen
