# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Find the differences between two builds, and choose those that nobody meant."""

import difflib
import re
from fnmatch import fnmatch

MOMENT_OF_THE_BUILD = re.compile(rb"20(?:2[6-9]|[3-9]\d)-\d\d-\d\d[T ]\d\d:\d\d")
LINES_SHOWN = 14


def differences(before, after) -> dict:
    """Compare two builds file by file.

    Dates with a time from 2026 on aren't compared, since they can be the moment of the build.

    Args:
        before: The content of each file in the first build, by its path.
        after: The same for the second build.

    Returns:
        What has happened to each file that isn't the same, by its path: that it is new, that it is gone, or the lines that
        changed.

    Example:
        >>> differences({"a.html": b"1", "b.html": b"2"}, {"b.html": b"2", "c.html": b"3"})
        {'a.html': 'is gone', 'c.html': 'is new'}
        >>> differences({"a.html": b"2026-05-01 10:00"}, {"a.html": b"2026-05-01 10:01"})
        {}
    """
    found = {}
    for name in sorted(before.keys() | after.keys()):
        if name not in after:
            found[name] = "is gone"
        elif name not in before:
            found[name] = "is new"
        elif _without_moment(before[name]) != _without_moment(after[name]):
            found[name] = _changed_lines(before[name], after[name])
    return found


def unexpected(found, intended) -> tuple[dict, list[str]]:
    """Sort out the differences that are meant.

    Args:
        found: The differences, by the name of the site and the file.
        intended: The reasons, by pattern. In a pattern, ``*`` stands for anything, also for ``/``.

    Returns:
        The differences that match no pattern, and the patterns that match no difference.

    Example:
        >>> unexpected({"plain/a.html": "is new", "plain/b.html": "is new"}, {"*/a.html": "why", "x": "why"})
        ({'plain/b.html': 'is new'}, ['x'])
    """
    unused = [pattern for pattern in intended if not any(fnmatch(name, pattern) for name in found)]
    return {name: what for name, what in found.items() if not any(fnmatch(name, pattern) for pattern in intended)}, unused


def read_intended(file) -> dict:
    """Read the list of differences that are meant.

    Args:
        file: The file, as a ``Path``. Each line has a pattern without spaces, and then the reason.

    Returns:
        The reasons, by pattern. Empty lines are skipped.

    Raises:
        OSError: If the file can't be read.
        ValueError: If a line has no reason.
    """
    lines = [line.split(maxsplit=1) for line in file.read_text(encoding="utf-8").splitlines() if line.strip()]
    for pattern, *reason in lines:
        if not reason:
            raise ValueError(str(file) + ": " + pattern + " has no reason")
    return dict(lines)


def _without_moment(content) -> bytes:
    """Take away what can be the moment of the build: dates with a time, from 2026 on.

    Args:
        content: The content of a file, as bytes.

    Returns:
        The rest.

    Example:
        >>> _without_moment(b"New 2026-05-01 10:00, old 2025-05-01 10:00")
        b'New , old 2025-05-01 10:00'
    """
    return MOMENT_OF_THE_BUILD.sub(b"", content)


def _changed_lines(before, after) -> str:
    r"""Show how a file has changed.

    Args:
        before: Its content in the first build, as bytes.
        after: Its content in the second build.

    Returns:
        The first 12 lines of the difference, in the form that ``diff`` has. Bytes that aren't UTF-8 are shown as escapes.
        Empty if only the line endings are different.

    Example:
        >>> print(_changed_lines(b"tea\nmilk\n", b"tea\ncoffee\n"))
        @@ -2 +2 @@
        -milk
        +coffee
    """
    old, new = (content.decode("utf-8", "backslashreplace").splitlines() for content in (before, after))
    return "\n".join(list(difflib.unified_diff(old, new, lineterm="", n=0))[2:LINES_SHOWN])
