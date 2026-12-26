# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Keep files between builds, outside the site, so that slow work is done once."""

import os
import tempfile
import time
from contextlib import suppress
from pathlib import Path

SECONDS_UNUSED = 90 * 24 * 60 * 60


def directory_for_kept_files() -> Path:
    """Find where programs keep files that can be made again.

    Returns:
        ``ssss`` in ``XDG_CACHE_HOME``, or in ``.cache`` in the home directory. It may not exist yet.
    """
    return Path(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "ssss")


class KeptFiles:
    """Keeps files by names that say what they hold, so that one with the right name is never out of date.

    Files that haven't been used for 90 days are removed when a new one is kept. If a file can't be saved, it is made again the
    next time.
    """

    def __init__(self, directory):
        """Choose where to keep files. Nothing is written yet.

        Args:
            directory: The directory, as a ``Path``. Only these files may be in it. If the path isn't a full one, since the
                computer has no home directory, nothing is kept.
        """
        self.__directory = directory
        self.__is_cleaned = not directory.is_absolute()

    def get(self, name, make) -> bytes | None:
        """Give what a file holds.

        Args:
            name: The name of the file. It must be another one if the file is to hold something else.
            make: A function without arguments that makes the content. It is only used if the file isn't kept.

        Returns:
            The content. ``None`` if the function gives nothing.
        """
        file = self.__directory / name
        with suppress(OSError):
            content = file.read_bytes()
            os.utime(file)
            if content:
                return content
        content = make()
        if content and self.__directory.is_absolute():
            with suppress(OSError):
                self.__save(file, content)
        return content

    def __save(self, file, content):
        """Save a file, whole or not at all, also if two builds save it at once.

        Args:
            file: The path of the file.
            content: What it holds.

        Raises:
            OSError: If it can't be saved.
        """
        self.__directory.mkdir(parents=True, exist_ok=True)
        self.__clean()
        with tempfile.NamedTemporaryFile(dir=self.__directory, delete=False) as unfinished:
            unfinished.write(content)
        os.replace(unfinished.name, file)

    def __clean(self):
        """Remove the files that nobody has used for long. It is done once.

        Raises:
            OSError: If a file can't be removed.
        """
        if not self.__is_cleaned:
            self.__is_cleaned = True
            for file in self.__directory.iterdir():
                if file.is_file() and file.stat().st_mtime < time.time() - SECONDS_UNUSED:
                    file.unlink()
