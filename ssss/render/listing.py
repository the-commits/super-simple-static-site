# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import os
from pathlib import Path
from urllib.parse import quote

from ssss.common.application.variables import application_default_data, application_default_encoding
from ssss.common.md.info import parse_date, read_meta
from ssss.render.engine import JinjaEngine
from ssss.render.route import BlogRoute
from ssss.render.specification import Matching, Visible
from ssss.render.value import Url


def posts(searchpath, directory, data=application_default_data(), route=BlogRoute(), names=None,
          encoding=application_default_encoding()) -> list[dict]:
    """List the Markdown pages in ``directory`` with their frontmatter.

    ``index.md``, files the site skips (prefixed with ``_`` or ``.``) and
    files that don't match the ``data`` pattern (so are never rendered) are
    left out. ``directory`` is relative to ``searchpath`` and must exist
    inside it. Pages are sorted newest first by ``date`` (see ``parse_date``);
    pages without a date, or with one that can't be parsed, come last. Their
    urls are where ``route`` publishes them. ``names`` are the source files of
    the site, by default every file in ``searchpath``, and are read in
    ``encoding``.
    """
    searchpath = Path(os.path.normpath(searchpath))
    post_directory = _post_directory(searchpath, directory)

    if names is None:
        names = JinjaEngine(str(searchpath)).names()

    result = []
    for name in names:
        md_file = searchpath / name
        if md_file.parent == post_directory and _is_listed(md_file) and Matching(data).is_satisfied_by(name):
            result.append(_post(md_file, route, name, encoding))
    # Sorting is stable, so pre-sorting by url gives posts with the same date
    # the same order on every filesystem.
    result.sort(key=lambda p: p["url"])

    dated = sorted((p for p in result if parse_date(p.get("date"))), key=lambda p: parse_date(p["date"]), reverse=True)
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


def _post(md_file, route, name, encoding) -> dict:
    published = route.published(name)
    meta = read_meta(md_file, encoding)
    meta.setdefault("title", md_file.stem.replace("-", " ").title())
    meta["url"] = quote(Url(published).value())
    meta["page_url"] = quote(route.page_url(published))
    return meta
