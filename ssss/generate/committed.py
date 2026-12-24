# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import io
import os
import subprocess
from functools import cached_property

from ssss.common.md import without_byte_order_mark


SET_BY_GIT_IN_HOOKS = ("GIT_DIR", "GIT_INDEX_FILE", "GIT_PREFIX")


class Committed:
    def __init__(self, directory, encoding):
        super().__init__()
        self.__directory = directory
        self.__encoding = encoding

    def before_change(self, name) -> str | None:
        if name not in self.__changed:
            return None
        committed = self.__git("cat-file", "--filters", "HEAD:./" + name).decode(self.__encoding, "replace")
        return without_byte_order_mark(io.StringIO(committed, newline=None).read())

    @cached_property
    def __changed(self):
        names = self.__git("diff", "--name-only", "--no-renames", "--diff-filter=M", "--relative", "-z", "HEAD", "--", ".")
        return set(os.fsdecode(names).split("\0"))

    def __git(self, *arguments):
        try:
            return subprocess.run(["git", "--no-optional-locks", *arguments], cwd=self.__directory, check=True,
                                  capture_output=True, env=_environment()).stdout
        except (OSError, subprocess.CalledProcessError):
            return b""


def _environment() -> dict:
    left_out = () if "GIT_WORK_TREE" in os.environ else SET_BY_GIT_IN_HOOKS
    return {name: value for name, value in os.environ.items() if name not in left_out}
