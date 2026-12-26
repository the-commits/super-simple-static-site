# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Keep what was read from the source, so that a small change doesn't need every page to be read again.

A normal build reads each file once and needs no cache. One that shows a site while it is written makes a new ``Site`` for each
change, and gives them all the same cache.
"""

import os
import time
from copy import deepcopy

NEWLY_SAVED = 2 * 10 ** 9


def read_again(kind, path, make) -> object:
    """Read a file without a cache. It is used in the same way as ``FileCache.of_file``.

    Args:
        kind: What is made from the file. It isn't used.
        path: The file. It isn't used.
        make: A function without arguments that reads the file.

    Returns:
        What the function gives.
    """
    return make()


class FileCache:
    """Keeps values that are made from files, each until its file changes.

    A file has changed if its time, its size or its identity on the disk is another. A file that was saved in the last two
    seconds is always read, since some disks can't tell two changes so close to each other apart.
    """

    def __init__(self, now=time.time_ns):
        """Start without any values.

        Args:
            now: A function that gives the time, in nanoseconds since 1970.
        """
        self.__now = now
        self.__kept = {}

    def of_file(self, kind, path, make) -> object:
        """Give a value that is made from a file. It is only made if the file is new or changed.

        Args:
            kind: What the value is, such as ``heading``. Values of different kinds are kept for the same file.
            path: The file.
            make: A function without arguments that reads the file and makes the value.

        Returns:
            The value. It is a copy, so it can be changed without changing what is kept.

        Raises:
            OSError: If the file can't be read. Other errors come from ``make``, and then nothing is kept.
        """
        state = self.__state(path)
        before, value = self.__kept.get((kind, str(path)), (None, None))
        if state is None or state != before:
            value = make()
            self.__kept[kind, str(path)] = (state, value)
        return deepcopy(value)

    def __state(self, path):
        """Describe a file, to see later if it has changed. It must be done before the file is read.

        Args:
            path: The file.

        Returns:
            Its times, size and identity. ``None`` if it was saved too recently to be sure.

        Raises:
            OSError: If the file isn't there.
        """
        found = os.stat(path)
        changed = max(found.st_mtime_ns, found.st_ctime_ns)
        if self.__now() - changed < NEWLY_SAVED:
            return None
        return found.st_mtime_ns, found.st_ctime_ns, found.st_size, found.st_ino, found.st_dev
