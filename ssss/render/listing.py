# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import os
from pathlib import Path

from ssss.common.application.variables import (
    application_default_blog_directory,
    application_default_data,
    application_default_encoding,
)
from ssss.common.md import parse_date, read_meta, sortable_moment, title_from_name
from ssss.render.engine import JinjaEngine
from ssss.render.page import Converter
from ssss.render.route import BlogRoute
from ssss.render.specification import Matching, Visible
from ssss.render.value import Url


def posts(searchpath, directory, route=BlogRoute(), names=None, encoding=application_default_encoding(),
          describe=None, converter=None) -> list[dict]:
    searchpath = Path(os.path.normpath(searchpath))
    post_directory = _post_directory(searchpath, directory)

    describe = describe or (lambda name: read_meta(searchpath / name, encoding))
    converter = converter or Converter()
    if names is None:
        names = filter(Matching(application_default_data()).is_satisfied_by, JinjaEngine(str(searchpath)).names())

    result = []
    for name in names:
        md_file = searchpath / name
        if md_file.parent == post_directory and _is_listed(md_file):
            meta = describe(name)
            title = meta.get("title") or converter.heading_in_source(md_file, encoding) or title_from_name(md_file.stem)
            result.append(meta | _addresses(name, route) | {"title": title})
    return newest_first(result)


def newest_first(found) -> list[dict]:
    ordered = sorted(found, key=lambda post: post["url"])
    dated = sorted((p for p in ordered if parse_date(p.get("date"))), key=lambda p: sortable_moment(p["date"]), reverse=True)
    undated = [p for p in ordered if not parse_date(p.get("date"))]
    return dated + undated


def _post_directory(searchpath, directory) -> Path:
    post_directory = Path(os.path.normpath(searchpath / directory))
    if post_directory != searchpath and searchpath not in post_directory.parents:
        raise ValueError("posts() directory is outside the source directory: " + str(directory))
    if not post_directory.is_dir() and post_directory != searchpath / application_default_blog_directory():
        raise FileNotFoundError("posts() directory not found: " + str(post_directory))
    return post_directory


def _is_listed(file) -> bool:
    return file.stem != "index" and Visible().is_satisfied_by(file.name)


def _addresses(name, route) -> dict:
    published = route.published(name)
    return {"url": Url(published).value(), "page_url": route.page_url(published)}
