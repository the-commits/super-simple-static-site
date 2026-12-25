# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Questions about source files: if they are published, if they match a pattern, and if they are binary."""

import os
import re
from pathlib import Path

from ssss.render.contract import Specification


class Visible(Specification):
    """The files that are published: all but drafts, templates and hidden files."""

    def is_satisfied_by(self, name):
        """Tell if a file is published.

        Args:
            name: The path of the file, counted from the source.

        Returns:
            False if the file, or any directory above it, has a name that starts with ``_`` or ``.``.

        Example:
            >>> Visible().is_satisfied_by("blog/a.md"), Visible().is_satisfied_by("_drafts/a.md")
            (True, False)
        """
        return not any(part.startswith(("_", ".")) for part in Path(name).parts)


class Matching(Specification):
    """The files whose paths match a pattern."""

    def __init__(self, pattern):
        """Choose the pattern.

        Args:
            pattern: A regular expression, such as the setting ``data``.
        """
        super().__init__()
        self.__pattern = pattern

    def is_satisfied_by(self, name):
        r"""Tell if the path of a file matches.

        Args:
            name: The path of the file, counted from the source.

        Returns:
            True if the beginning of the path matches. Without a ``$`` last in the pattern, anything can follow.

        Example:
            >>> pages = Matching(r".*\.md$")
            >>> pages.is_satisfied_by("blog/a.md"), pages.is_satisfied_by("blog/a.md.txt")
            (True, False)
        """
        return re.match(self.__pattern, name) is not None


class Binary(Specification):
    """The files that aren't text. They must be copied, since reading them as templates would fail or damage them.

    Attributes:
        START: How many bytes to look at.
        PDF: How a PDF file starts. It can be without NUL bytes at its beginning.
    """

    START = 8000
    PDF = b"%PDF-"

    def __init__(self, searchpath, encoding):
        """Choose where the files are.

        Args:
            searchpath: The source directory.
            encoding: The encoding of the source files.

        Raises:
            LookupError: If there is no such encoding.
        """
        super().__init__()
        self.__searchpath = searchpath
        self.__text_has_nul = b"\0" in "a".encode(encoding)

    def is_satisfied_by(self, name):
        """Look at the beginning of a file.

        Args:
            name: The path of the file, counted from the source.

        Returns:
            True if it has a NUL byte, or if it is a PDF file. Always False when the encoding is one that writes text with NUL
            bytes, such as UTF-16, because then they say nothing.

        Raises:
            OSError: If the file can't be read.
        """
        if self.__text_has_nul:
            return False
        with open(os.path.join(self.__searchpath, name), "rb") as file:
            start = file.read(self.START)
        return b"\0" in start or start.startswith(self.PDF)
