# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Find out which Chromium a browser is built on."""

import mmap
import re


def chromium_version(program) -> str:
    """Read the version of Chromium in the program of a browser.

    Browsers such as Opera have version numbers of their own, but need the driver for the Chromium that is in them.

    Args:
        program: The path of the program itself, not of a script that starts it.

    Returns:
        The first number of the version, as text.

    Raises:
        ValueError: If the program isn't built on Chromium.
        OSError: If it can't be read.
    """
    with open(program, "rb") as file, mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as content:
        found = re.search(rb"Chrome/(\d+)\.\d", content)
        if not found:
            raise ValueError(str(program) + " is not built on Chromium")
        return found.group(1).decode("ascii")
