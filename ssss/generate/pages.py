# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import re
from html import unescape
from pathlib import PurePosixPath

from ssss.common.fs.directory import files_of_build
from ssss.common.md import iso_moment_with_offset, one_line, title_from_name
from ssss.render import MarkdownName, MarkdownUrl, Url
from ssss.render.topics import topic_titles

INDEX = "index.html"
HEADING_FROM_MARKDOWN = re.compile(r"<h1>(.*?)</h1>", re.DOTALL)
ANY_HEADING = re.compile(r"<h1\s[^>]*>(.*?)</h1>", re.DOTALL)
TAG = re.compile(r"<[^>]+>")
LINE_BREAK = re.compile(r"\s*\n\s*")


def built_pages(outpath, route, encoding, copies, site_description, meta_of_built) -> list[dict]:
    pages = []
    for html_file in sorted(files_of_build(outpath, "*.html")):
        file = html_file.relative_to(outpath)
        content = html_file.read_text(encoding=encoding)
        about = _about(meta_of_built(file.as_posix()), file, content, site_description)
        pages.append(_addresses(file, route, copies) | about | {"content": content})
    return pages


def is_post(page, blog_url) -> bool:
    file = PurePosixPath("/", page["file"])
    return bool(page["date"]) or (file.parent == PurePosixPath(blog_url) and file.name != INDEX)


def _addresses(file, route, copies) -> dict:
    return {
        "file": file.as_posix(),
        "url": Url(file).value(),
        "markdown_url": MarkdownUrl(file).value() if MarkdownName(file).value() in copies else None,
        "page_url": route.page_url(file),
    }


def _about(own_meta, file, content, site_description) -> dict:
    meta = {key: one_line(value) for key, value in own_meta.items()}
    return {
        "topics": topic_titles(own_meta.get("topics")),
        "title": meta.get("title") or _heading(content) or title_from_name(file.stem),
        "description": meta.get("description", site_description),
        "date": meta.get("date"),
        "updated": meta.get("updated"),
        "lastmod": iso_moment_with_offset(meta.get("updated")),
        "changefreq": meta.get("changefreq") or "monthly",
        "priority": meta.get("priority") or ("1.0" if file.as_posix() == INDEX else "0.5"),
    }


def _heading(content) -> str:
    found = HEADING_FROM_MARKDOWN.search(content) or ANY_HEADING.search(content)
    return unescape(LINE_BREAK.sub(" ", TAG.sub("", found.group(1))).strip()) if found else ""
