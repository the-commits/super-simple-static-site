# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import re

IMAGE = re.compile(r'<img [^>]*src="/([^"]+)"')


def problems(built, posts, images) -> list[str]:
    pages = sorted((built / "blog").glob("post-*.html"))
    found = [] if len(pages) == posts else [str(posts) + " posts became " + str(len(pages)) + " pages"]
    for page in pages:
        linked = set(IMAGE.findall(page.read_text(encoding="utf-8")))
        if len(linked) != images or not all((built / image).is_file() for image in linked):
            found.append(page.name + " links to " + str(len(linked)) + " images: " + ", ".join(sorted(linked)))
    return found + _missing_in_lists(built, [page.name for page in pages])


def _missing_in_lists(built, names) -> list[str]:
    found = []
    for name in ("sitemap.xml", "rss.xml", "llms.txt", "blog/index.html"):
        text = (built / name).read_text(encoding="utf-8")
        missing = set(names) - set(re.findall(r"post-\d+\.html", text))
        if missing:
            found.append(name + " lacks " + str(len(missing)) + " posts, such as " + min(missing))
    return found


def contents(directory) -> dict:
    return {path.relative_to(directory).as_posix(): path.read_bytes() for path in directory.rglob("*") if path.is_file()}
