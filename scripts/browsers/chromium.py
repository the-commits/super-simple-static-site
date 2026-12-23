# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import mmap
import re


def chromium_version(program) -> str:
    """The major version of Chromium in a browser built on it, whose own version can be another one."""
    with open(program, "rb") as file, mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as content:
        found = re.search(rb"Chrome/(\d+)\.\d", content)
        if not found:
            raise ValueError(str(program) + " is not built on Chromium")
        return found.group(1).decode("ascii")
