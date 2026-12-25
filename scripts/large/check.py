# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Check that a large site was built right."""

import re

IMAGE = re.compile(r'<img [^>]*src="/([^"]+)"')


def problems(built, posts, images) -> list[str]:
    """Look for posts that are missing or that lack images.

    Args:
        built: Where the site is built, as a ``Path``.
        posts: How many posts there should be.
        images: How many different images each post should show.

    Returns:
        What is wrong, one text for each problem. Empty if all is well.
    """
    pages = sorted((built / "blog").glob("post-*.html"))
    found = [] if len(pages) == posts else [str(posts) + " posts became " + str(len(pages)) + " pages"]
    for page in pages:
        linked = set(IMAGE.findall(page.read_text(encoding="utf-8")))
        if len(linked) != images or not all((built / image).is_file() for image in linked):
            found.append(page.name + " links to " + str(len(linked)) + " images: " + ", ".join(sorted(linked)))
    return found + _missing_in_lists(built, [page.name for page in pages])


def _missing_in_lists(built, names) -> list[str]:
    """Look for posts that aren't in the sitemap, the feed, ``llms.txt`` or the index of the blog.

    Args:
        built: Where the site is built, as a ``Path``.
        names: The file names of the built posts.

    Returns:
        One text for each list that lacks posts, with their number and the first of them.

    Raises:
        FileNotFoundError: If one of the lists is missing.
    """
    found = []
    for name in ("sitemap.xml", "rss.xml", "llms.txt", "blog/index.html"):
        text = (built / name).read_text(encoding="utf-8")
        missing = set(names) - set(re.findall(r"post-\d+\.html", text))
        if missing:
            found.append(name + " lacks " + str(len(missing)) + " posts, such as " + min(missing))
    return found


def contents(directory) -> dict:
    """Read all files in a directory, at any depth, to compare two builds.

    Args:
        directory: The directory, as a ``Path``.

    Returns:
        The content of each file, as bytes, by its path from the directory. Empty if there is no such directory.
    """
    return {path.relative_to(directory).as_posix(): path.read_bytes() for path in directory.rglob("*") if path.is_file()}
