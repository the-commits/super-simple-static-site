# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import io
import os
import subprocess
from collections import Counter
from collections.abc import Iterator
from functools import cached_property
from uuid import uuid4

from ssss.common.md import meta_of, parse_date, without_byte_order_mark
from ssss.render import Visible

OLD, NEW = 0, 1
A_FILE = b"100"
SET_BY_GIT_IN_HOOKS = ("GIT_DIR", "GIT_INDEX_FILE", "GIT_PREFIX")


class Committed:
    def __init__(self, directory, encoding, is_page):
        super().__init__()
        self.__directory = directory
        self.__encoding = encoding
        self.__is_page = is_page

    def before_change(self, name) -> str | None:
        return self.__changed.get(name)

    def before_last_commit(self) -> dict[str, str]:
        commits = "HEAD^", "HEAD"
        removed = _only_visible(self.__pages("D", OLD, *commits))
        added = _only_visible(self.__pages("A", NEW, *commits)) if removed else {}
        return _before_new_name(removed, added) | self.__pages("M", OLD, *commits)

    def last_moment(self) -> str:
        return "".join(self.__git("rev-list", "-1", "--format=%cI", "HEAD", "--").decode().split()[-1:])

    @cached_property
    def __changed(self):
        return self.__pages("M", OLD, "HEAD")

    def __pages(self, kind, side, *commits) -> dict[str, str]:
        here = self.__git("rev-parse", "--show-prefix").rstrip(b"\n")
        blobs = {path: blob for path, blob in self.__files(kind, side, *commits)
                 if b"\n" not in path and self.__is_page(os.fsdecode(path[len(here):]))}
        if not blobs:
            return {}
        mark = uuid4().hex
        asked = b"".join(blob + b" " + path + b"\n" for path, blob in blobs.items())
        answer = self.__git("cat-file", "--filters", "--batch=" + mark + "%(rest)", asked=asked)
        found = {path: page[:-1] for path, _, page in (part.partition(b"\n") for part in answer.split(mark.encode())[1:])}
        return {os.fsdecode(path[len(here):]): self.__text(found[path.lstrip(b" \t")])
                for path in blobs if path.lstrip(b" \t") in found}

    def __files(self, kind, side, *commits) -> Iterator[tuple[bytes, bytes]]:
        listed = self.__git("-c", "diff.relative=false", "diff", "--raw", "--no-abbrev", "--no-renames",
                            "--diff-filter=" + kind, "-z", *commits, "--", ".").split(b"\0")
        described = ((path, about[1:].split()) for about, path in zip(listed[::2], listed[1::2]))
        return ((path, about[2 + side]) for path, about in described if about[side].startswith(A_FILE))

    def __text(self, page) -> str:
        return without_byte_order_mark(io.StringIO(page.decode(self.__encoding, "replace"), newline=None).read())

    def __git(self, *arguments, asked=None) -> bytes:
        try:
            return subprocess.run(["git", "--no-optional-locks", *arguments], cwd=self.__directory, check=True,
                                  capture_output=True, env=_environment(), input=asked).stdout
        except (OSError, subprocess.CalledProcessError):
            return b""


def _only_visible(pages) -> dict[str, str]:
    return {name: page for name, page in pages.items() if Visible().is_satisfied_by(name)}


def _before_new_name(removed, added) -> dict[str, str]:
    old, new = _only_ones_by_date(removed), _only_ones_by_date(added)
    return {new[date]: removed[old[date]] for date in old.keys() & new.keys()}


def _only_ones_by_date(pages) -> dict[str, str]:
    dates = {name: meta_of(page).get("date") for name, page in pages.items()}
    count = Counter(dates.values())
    return {date: name for name, date in dates.items() if count[date] == 1 and parse_date(date)}


def _environment() -> dict:
    left_out = () if "GIT_WORK_TREE" in os.environ else SET_BY_GIT_IN_HOOKS
    return {name: value for name, value in os.environ.items() if name not in left_out}
