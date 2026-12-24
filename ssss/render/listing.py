# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import os
from pathlib import Path

from ssss.common.application.variables import application_default_data, application_default_encoding
from ssss.common.md import parse_date, read_meta, sortable_moment, title_from_name
from ssss.render.engine import JinjaEngine
from ssss.render.route import BlogRoute
from ssss.render.specification import Matching, Visible
from ssss.render.value import Url


def posts(searchpath, directory, data=application_default_data(), route=BlogRoute(), names=None,
          encoding=application_default_encoding(), describe=None) -> list[dict]:
    searchpath = Path(os.path.normpath(searchpath))
    post_directory = _post_directory(searchpath, directory)

    describe = describe or (lambda name: read_meta(searchpath / name, encoding))
    if names is None:
        names = JinjaEngine(str(searchpath)).names()

    result = []
    for name in names:
        md_file = searchpath / name
        if md_file.parent == post_directory and _is_listed(md_file) and Matching(data).is_satisfied_by(name):
            result.append(_post(name, route, describe(name)))
    return _newest_first(sorted(result, key=lambda post: post["url"]))


def _newest_first(result) -> list[dict]:
    dated = sorted((p for p in result if parse_date(p.get("date"))), key=lambda p: sortable_moment(p["date"]), reverse=True)
    undated = [p for p in result if not parse_date(p.get("date"))]
    return dated + undated


def _post_directory(searchpath, directory) -> Path:
    post_directory = Path(os.path.normpath(searchpath / directory))
    if post_directory != searchpath and searchpath not in post_directory.parents:
        raise ValueError("posts() directory is outside the source directory: " + str(directory))
    if not post_directory.is_dir():
        raise FileNotFoundError("posts() directory not found: " + str(post_directory))
    return post_directory


def _is_listed(file) -> bool:
    return file.suffix == ".md" and file.name != "index.md" and Visible().is_satisfied_by(file.name)


def _post(name, route, meta) -> dict:
    published = route.published(name)
    addresses = {"url": Url(published).value(), "page_url": route.page_url(published)}
    return {"title": title_from_name(Path(name).stem)} | meta | addresses
