# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Empty the output before a build, but only if ssss has built what is in it.

``output`` in ``ssss.yml`` can be any directory. Without this check, a mistake there would delete the files of someone.
"""

import os
import re
from pathlib import Path

from ssss.common.application.variables import application_default_output
from ssss.common.fs.directory import IN_EVERY_BUILD, MARK_OF_BUILD, NEVER_BUILT, is_marked_as_build, make_empty

ROBOTS_OF_SSSS = re.compile(
    r"User-agent: \*\n(Content-Signal: .*\n)?Allow: /\n(\nSitemap: .*/sitemap\.xml)?(\nAgentmap: .+)?\n?")
START_OF_LLMS_BY_SSSS = b"\xef\xbb\xbf"


def empty_output(directory, searchpath):
    """Remove the last build, and mark the directory as a build of ssss.

    A build has two marks, ``.ssss`` and ``robots.txt``. The first is made before anything is removed, and the second is
    removed last and made again, empty, at once. So the next build isn't refused, even if this one is stopped halfway.

    Args:
        directory: Where the site is built. It must exist. ``.git`` in it is kept.
        searchpath: The source directory.

    Raises:
        ValueError: If the directory holds files that ssss didn't build. Nothing is removed then.
        OSError: If something can't be read or removed.
    """
    _refuse_what_is_not_a_build(Path(directory), Path(searchpath))
    if not Path(directory, MARK_OF_BUILD).is_file():
        Path(directory, MARK_OF_BUILD).touch()
    make_empty(directory, keep=(*NEVER_BUILT, IN_EVERY_BUILD))
    make_empty(directory, keep=NEVER_BUILT)
    Path(directory, IN_EVERY_BUILD).touch()


def _refuse_what_is_not_a_build(directory, searchpath):
    """Refuse to empty a directory that holds anything else than a build.

    Args:
        directory: Where the site is to be built, as a ``Path``.
        searchpath: The source directory, as a ``Path``.

    Raises:
        ValueError: If there is a file with content, and neither the marks nor the files show that ssss built it. Also if the
            mark ``.ssss`` is a directory.
    """
    if (directory / MARK_OF_BUILD).is_dir():
        raise ValueError(str(directory / MARK_OF_BUILD) + " is no file. Remove it, or give the output a directory of its own.")
    content = _first_file_with_content(directory)
    if content and not (is_marked_as_build(directory) or _is_built_by_an_older_ssss(directory, searchpath)):
        raise ValueError(
            "output " + str(directory) + " is emptied before every build, but holds files that ssss did not build, such as "
            + _readable(content.relative_to(directory)) + ". Give the output a directory of its own, or empty this one "
            "yourself if you don't need the files, also if an older ssss built it.")


def _readable(path) -> str:
    """Write a path so that it can be shown, whatever bytes it has.

    Args:
        path: The path.

    Returns:
        The path as text. Bytes that aren't UTF-8 become a mark for unknown letters.
    """
    return os.fsencode(path.as_posix()).decode("utf-8", "replace")


def _first_file_with_content(directory) -> Path | None:
    """Find a file that would be lost if the directory was emptied.

    Args:
        directory: The directory, as a ``Path``.

    Returns:
        The first one in alphabetical order, at any depth. ``None`` if there are only empty files and directories. ``.git`` and
        ``.ssss`` at the top don't count, since they aren't removed.
    """
    entries = (entry for entry in sorted(directory.iterdir()) if entry.name not in NEVER_BUILT)
    return next(filter(None, map(_with_content, entries)), None)


def _with_content(entry) -> Path | None:
    """Find a file with content at a path or below it.

    Args:
        entry: A file or a directory, as a ``Path``.

    Returns:
        The path itself, or the first file below it that isn't empty. ``None`` if there is none. A symbolic link counts as a
        file with content, and isn't followed.
    """
    if entry.is_dir() and not entry.is_symlink():
        return next(filter(None, map(_with_content, sorted(entry.iterdir()))), None)
    return entry if entry.lstat().st_size else None


def _is_built_by_an_older_ssss(directory, searchpath) -> bool:
    """Tell if a directory without the mark ``.ssss`` looks like a build from a version that didn't write it.

    Args:
        directory: Where the site is to be built, as a ``Path``.
        searchpath: The source directory, as a ``Path``. If it has a ``robots.txt`` of its own, that of the build can look like
            anything.

    Returns:
        False without ``robots.txt``, since every build has one. Otherwise True if the directory is the usual one,
        ``site/build``, or if ``robots.txt`` and either ``llms.txt`` or the two feeds are like those of ssss.
    """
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
    """Read a file that may be missing.

    Args:
        file: The file, as a ``Path``.

    Returns:
        Its content. Empty if it isn't a file.
    """
    return file.read_bytes() if file.is_file() else b""
