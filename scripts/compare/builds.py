# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import difflib
import re
from fnmatch import fnmatch

MOMENT_OF_THE_BUILD = re.compile(rb"20(?:2[6-9]|[3-9]\d)-\d\d-\d\d[T ]\d\d:\d\d")
LINES_SHOWN = 14


def differences(before, after) -> dict:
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
    unused = [pattern for pattern in intended if not any(fnmatch(name, pattern) for name in found)]
    return {name: what for name, what in found.items() if not any(fnmatch(name, pattern) for pattern in intended)}, unused


def read_intended(file) -> dict:
    lines = (line.split(maxsplit=1) for line in file.read_text(encoding="utf-8").splitlines() if line.strip())
    return {pattern: reason for pattern, reason in lines}


def _without_moment(content) -> bytes:
    return MOMENT_OF_THE_BUILD.sub(b"", content)


def _changed_lines(before, after) -> str:
    old, new = (content.decode("utf-8", "backslashreplace").splitlines() for content in (before, after))
    return "\n".join(list(difflib.unified_diff(old, new, lineterm="", n=0))[2:LINES_SHOWN])
