# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import os
import re
from pathlib import Path

from ssss.common.application.variables import application_default_output
from ssss.common.fs.directory import NEVER_BUILT, make_empty

MARK = ".ssss"
IN_EVERY_BUILD = "robots.txt"
ROBOTS_OF_SSSS = re.compile(
    r"User-agent: \*\n(Content-Signal: .*\n)?Allow: /\n(\nSitemap: .*/sitemap\.xml)?(\nAgentmap: .+)?\n?")
START_OF_LLMS_BY_SSSS = b"\xef\xbb\xbf"


def empty_output(directory, searchpath):
    _refuse_what_is_not_a_build(Path(directory), Path(searchpath))
    if not Path(directory, MARK).is_file():
        Path(directory, MARK).touch()
    make_empty(directory, keep=(*NEVER_BUILT, IN_EVERY_BUILD))
    make_empty(directory, keep=NEVER_BUILT)
    Path(directory, IN_EVERY_BUILD).touch()


def _refuse_what_is_not_a_build(directory, searchpath):
    if (directory / MARK).is_dir():
        raise ValueError(str(directory / MARK) + " is no file. Remove it, or give the output a directory of its own.")
    content = _first_file_with_content(directory)
    if content and not (_is_marked(directory) or _is_built_by_an_older_ssss(directory, searchpath)):
        raise ValueError(
            "output " + str(directory) + " is emptied before every build, but holds files that ssss did not build, such as "
            + _readable(content.relative_to(directory)) + ". Give the output a directory of its own, or empty this one "
            "yourself if you don't need the files, also if an older ssss built it.")


def _readable(path) -> str:
    return os.fsencode(path.as_posix()).decode("utf-8", "replace")


def _is_marked(directory) -> bool:
    return (directory / MARK).is_file() and (directory / IN_EVERY_BUILD).is_file()


def _first_file_with_content(directory) -> Path | None:
    entries = (entry for entry in sorted(directory.iterdir()) if entry.name not in NEVER_BUILT)
    return next(filter(None, map(_with_content, entries)), None)


def _with_content(entry) -> Path | None:
    if entry.is_dir() and not entry.is_symlink():
        return next(filter(None, map(_with_content, sorted(entry.iterdir()))), None)
    return entry if entry.lstat().st_size else None


def _is_built_by_an_older_ssss(directory, searchpath) -> bool:
    if not (directory / IN_EVERY_BUILD).is_file():
        return False
    usual_place = Path(application_default_output()).parts
    if directory.parts[-len(usual_place):] == usual_place:
        return True
    robots, rss, feed, llms = (_bytes_of(directory / name) for name in ("robots.txt", "rss.xml", "feed.xml", "llms.txt"))
    is_robots_of_ssss = ROBOTS_OF_SSSS.fullmatch(robots.replace(b"\r\n", b"\n").decode("utf-8", "replace"))
    has_files_of_ssss = llms.startswith(START_OF_LLMS_BY_SSSS) or (rss and rss == feed)
    return bool((is_robots_of_ssss or (searchpath / "robots.txt").is_file()) and has_files_of_ssss)


def _bytes_of(file) -> bytes:
    return file.read_bytes() if file.is_file() else b""
