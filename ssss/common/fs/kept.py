# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Keep files between builds, outside the site, so that slow work is done once."""

import os
import re
import tempfile
import time
from contextlib import suppress
from pathlib import Path

UNFINISHED = {"prefix": "unfinished-", "suffix": ".ssss"}
SECONDS_UNUSED = 90 * 24 * 60 * 60


def directory_for_kept_files() -> Path:
    """Find where programs keep files that can be made again.

    Returns:
        ``ssss`` in ``XDG_CACHE_HOME``, or in ``.cache`` in the home directory. It may not exist yet.
    """
    return Path(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "ssss")


class KeptFiles:
    """Keeps files by names that say what they hold, so that one with the right name is never out of date.

    Files that haven't been used for 90 days are removed when a new one is kept. Other files in the same directory are left
    alone. If a file can't be saved, it is made again the next time.
    """

    def __init__(self, directory, pattern):
        """Choose where to keep files. Nothing is written yet.

        Args:
            directory: The directory, as a ``Path``. If it isn't a full path, since the computer has no home directory, nothing
                is kept.
            pattern: A regular expression for the names of all files that are kept.
        """
        self.__directory = directory
        self.__pattern = re.compile(pattern + r"|unfinished-\w+\.ssss")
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
            if content:
                with suppress(OSError):
                    os.utime(file)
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
        number, unfinished = tempfile.mkstemp(dir=self.__directory, **UNFINISHED)
        try:
            with open(number, "wb") as opened:
                opened.write(content)
            os.replace(unfinished, file)
        except OSError:
            os.unlink(unfinished)
            raise

    def __clean(self):
        """Remove the files that nobody has used for long. It is done once.

        Raises:
            OSError: If a file can't be removed.
        """
        if not self.__is_cleaned:
            self.__is_cleaned = True
            long_ago = time.time() - SECONDS_UNUSED
            for file in self.__directory.iterdir():
                if self.__pattern.fullmatch(file.name) and file.is_file() and file.stat().st_mtime < long_ago:
                    file.unlink()
