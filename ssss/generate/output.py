# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import os
import re
from pathlib import Path

from ssss.common.application.variables import application_default_output
from ssss.common.fs.directory import make_empty

FILE_IN_EVERY_BUILD = ".ssss"
KEPT = (".git", FILE_IN_EVERY_BUILD)
ROBOTS_OF_SSSS = re.compile(
    r"User-agent: \*\n(Content-Signal: .*\n)?Allow: /\n(\nSitemap: \S*/sitemap\.xml)?(\nAgentmap: \S+)?\n?")
START_OF_LLMS_BY_SSSS = b"\xef\xbb\xbf"


def empty_output(directory):
    if _has_content(directory) and not _is_built_by_ssss(directory):
        raise ValueError("output " + directory + " is emptied before every build, but holds files that ssss did not build. "
                         "Empty it yourself, or give it a directory of its own.")
    Path(directory, FILE_IN_EVERY_BUILD).touch()
    make_empty(directory, keep=KEPT)


def _has_content(directory) -> bool:
    entries = [entry for entry in Path(directory).iterdir() if entry.name not in KEPT] if os.path.isdir(directory) else []
    return any(map(_has_size, entries))


def _has_size(entry) -> bool:
    if entry.is_dir() and not entry.is_symlink():
        return any(map(_has_size, entry.iterdir()))
    return entry.lstat().st_size > 0


def _is_built_by_ssss(directory) -> bool:
    return os.path.isfile(os.path.join(directory, FILE_IN_EVERY_BUILD)) or _is_built_by_an_older_ssss(Path(directory))


def _is_built_by_an_older_ssss(directory) -> bool:
    robots, rss, feed, llms = (_bytes_of(directory / name) for name in ("robots.txt", "rss.xml", "feed.xml", "llms.txt"))
    is_the_usual_place = directory == Path(application_default_output()).absolute()
    has_llms = llms.startswith(START_OF_LLMS_BY_SSSS) and ROBOTS_OF_SSSS.fullmatch(robots.decode("utf-8", "replace"))
    return bool(robots) and bool(is_the_usual_place or has_llms or (rss and rss == feed))


def _bytes_of(file) -> bytes:
    return file.read_bytes() if file.is_file() else b""
