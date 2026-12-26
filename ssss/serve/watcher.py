# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Notice when files change, by comparing their times and sizes. It works in the same way on every system."""

import os
from stat import S_ISDIR


class Watcher:
    """Finds what has changed since it was asked before.

    A change counts when two looks in a row are alike, since many programs save a file in more than one step. Files whose names
    start with a dot are never looked at. ssss doesn't publish them, and editors use such names while they save.

    Attributes:
        is_settling: Whether the last look found a change that isn't told yet. Then it is good to look again soon.
    """

    def __init__(self, places):
        """Take the first look.

        Args:
            places: A function without arguments that tells where to look: a list of files and directories, a list of
                directories to leave out, and whether links to directories are followed. It is called for each look.
        """
        self.__places = places
        self.__told = self.__last = self.__look()
        self.is_settling = False

    def changes(self) -> set[str]:
        """Look again.

        Returns:
            The paths of the files that are new, changed or removed. Each change is told once. Empty while files still change.
        """
        now = self.__look()
        settled, self.__last = now == self.__last, now
        self.is_settling = not settled
        if not settled:
            return set()
        changed = {path for path in now.keys() | self.__told.keys() if now.get(path) != self.__told.get(path)}
        self.__told = now
        return changed

    def __look(self):
        """Describe every file.

        Returns:
            The times, size and identity of each file, by its path. Files that disappear meanwhile are left out. Directories
            are there too, but only to tell if they exist, since their times change whenever an editor saves in its own way.
        """
        places, left_out, followlinks = self.__places()
        left_out = {os.path.normpath(directory) for directory in left_out}
        found = {}
        for path in _files(places, left_out, followlinks):
            try:
                state = os.stat(path)
            except OSError:
                continue
            is_directory = S_ISDIR(state.st_mode)
            found[path] = () if is_directory else (state.st_mtime_ns, state.st_ctime_ns, state.st_size, state.st_ino)
        return found


def _files(places, left_out, followlinks):
    """List the files and directories to look at.

    Args:
        places: Files and directories. Those that are missing have no files.
        left_out: The directories to leave out, as texts.
        followlinks: Whether links to directories are followed.

    Yields:
        The path of each, as text.
    """
    for place in map(str, places):
        if not os.path.isdir(place):
            yield place
        for directory, below, files in os.walk(place, followlinks=followlinks):
            below[:] = [name for name in below if name[0] != "." and os.path.join(directory, name) not in left_out]
            yield directory
            yield from (os.path.join(directory, name) for name in files if name[0] != ".")
