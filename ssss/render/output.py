# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""The directory that a site is built in."""

import os
import shutil

from ssss.common.fs.directory import create_directory_if_not_exists
from ssss.common.steps import Steps
from ssss.render.value import Name


class Output:
    """Writes files in the built site, and makes the directories that they need.

    Attributes:
        directory: Where the site is built.
        copies: The paths of the Markdown copies that were written, as text.
    """

    def __init__(self, directory, encoding, steps=None):
        """Choose where to write. Nothing is written yet.

        Args:
            directory: Where the site is built.
            encoding: The encoding of the files.
            steps: The ``Steps`` of the build. Without it, nothing can change what is written.
        """
        super().__init__()
        self.directory = directory
        self.copies = set()
        self.__encoding = encoding
        self.__steps = steps or Steps()

    def write(self, name, make):
        """Make a text and write it in a file, in the step ``write``. A file that is already there is replaced.

        Args:
            name: The path in the built site, as a ``Value``.
            make: A function without arguments that gives the text. Its line endings stay as they are.

        Raises:
            OSError: If the file can't be written.
            UnicodeEncodeError: If the encoding of the site lacks a letter. Errors in the function come as they are.
        """
        text = self.__steps.run("write", name.value(), make)
        with open(self.__path(name), "w", encoding=self.__encoding, newline="") as file:
            file.write(text)

    def write_copy(self, name, text):
        """Write the Markdown copy of a page, and remember that the page has one.

        Args:
            name: The path of the copy in the built site, as a ``Value``.
            text: The text of the copy.

        Raises:
            OSError: If the file can't be written.
            UnicodeEncodeError: If the encoding of the site lacks a letter.
        """
        self.copies.add(name.value())
        self.write(name, lambda: text)

    def has(self, name) -> bool:
        """Tell if there is a file or a directory with a certain name.

        Args:
            name: The path in the built site, as text.

        Returns:
            True if there is.
        """
        return os.path.lexists(os.path.join(self.directory, name))

    def write_as_given(self, name, content):
        """Write a file that a plugin has made. A text goes through the step ``write``, and is written as UTF-8.

        Args:
            name: The path in the built site, as text.
            content: The text, or the bytes.

        Raises:
            OSError: If the file can't be written.
        """
        is_text = isinstance(content, str)
        content = self.__steps.run("write", name, lambda: content).encode("utf-8") if is_text else content
        with open(self.__path(Name(name)), "wb") as file:
            file.write(content)

    def copy(self, file, name):
        """Copy a file, such as an image, without changing its content.

        Args:
            file: The full path of the source file.
            name: The path in the built site, as a ``Value``.

        Raises:
            OSError: If the file can't be read or written.
        """
        shutil.copyfile(file, self.__path(name))

    def __path(self, name):
        """Find the full path of a file, and make its directory.

        Args:
            name: The path in the built site, as a ``Value``.

        Returns:
            The full path.
        """
        path = os.path.join(self.directory, name.value())
        create_directory_if_not_exists(os.path.dirname(path))
        return path
