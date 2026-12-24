# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import os
import re
from contextlib import contextmanager
from pathlib import Path

from ssss.common.application.variables import application_default_output
from ssss.common.fs.directory import NEVER_BUILT, files_of_build, make_empty

MARK = ".ssss"
UNFINISHED = "unfinished\n"
ROBOTS_OF_SSSS = re.compile(
    r"User-agent: \*\n(Content-Signal: .*\n)?Allow: /\n(\nSitemap: \S*/sitemap\.xml)?(\nAgentmap: \S+)?\n?")
START_OF_LLMS_BY_SSSS = b"\xef\xbb\xbf"


@contextmanager
def emptied_output(directory, searchpath):
    mark = Path(directory, MARK)
    if os.path.lexists(mark) and (mark.is_symlink() or not mark.is_file()):
        raise ValueError(str(mark) + " is no file. Remove it, or give the output a directory of its own.")
    is_a_build = _is_marked(directory) or _is_built_by_an_older_ssss(Path(directory), Path(searchpath))
    if _has_content(directory) and not is_a_build:
        raise ValueError("output " + directory + " is emptied before every build, but holds files that ssss did not build. "
                         "Empty it yourself, or give it a directory of its own.")
    mark.write_text(UNFINISHED, encoding="utf-8")
    try:
        make_empty(directory, keep=NEVER_BUILT)
        yield
    finally:
        mark.write_bytes(b"".join(os.fsencode(name) + b"\n" for name in _names_in(directory)))


def _names_in(directory) -> list[str]:
    return sorted(file.relative_to(directory).as_posix() for file in files_of_build(directory))


def _is_marked(directory) -> bool:
    written = _bytes_of(Path(directory, MARK))
    names = written.splitlines()
    still_there = [name for name in names if os.path.lexists(os.path.join(os.fsencode(directory), name))]
    return written == UNFINISHED.encode() or (bool(names) and len(still_there) * 2 >= len(names))


def _has_content(directory) -> bool:
    return any(_has_size(entry) for entry in Path(directory).iterdir() if entry.name not in NEVER_BUILT)


def _has_size(entry) -> bool:
    if entry.is_dir() and not entry.is_symlink():
        return any(map(_has_size, entry.iterdir()))
    return entry.lstat().st_size > 0


def _is_built_by_an_older_ssss(directory, searchpath) -> bool:
    robots, rss, feed, llms = (_bytes_of(directory / name) for name in ("robots.txt", "rss.xml", "feed.xml", "llms.txt"))
    is_the_usual_place = directory == Path(application_default_output()).absolute()
    is_robots_of_ssss = ROBOTS_OF_SSSS.fullmatch(robots.decode("utf-8", "replace")) or (searchpath / "robots.txt").is_file()
    has_files_of_ssss = llms.startswith(START_OF_LLMS_BY_SSSS) or (rss and rss == feed)
    return bool(robots) and bool(is_the_usual_place or (is_robots_of_ssss and has_files_of_ssss))


def _bytes_of(file) -> bytes:
    return file.read_bytes() if file.is_file() else b""
