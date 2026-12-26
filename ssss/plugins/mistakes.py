# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Tell mistakes in plugins with the name of the plugin, the file and the line."""

import functools
import traceback
from pathlib import Path


class Origin:
    """Where a plugin comes from.

    Attributes:
        name: The name of the plugin.
    """

    def __init__(self, name, place):
        """Remember where the plugin is.

        Args:
            name: The name of the plugin.
            place: The file or directory that holds its code.
        """
        self.name = name
        self.__place = Path(place)

    def __str__(self):
        """Name the plugin in a message.

        Returns:
            The word plugin and its name.
        """
        return "plugin " + self.name

    def mistake(self, error, step="") -> ValueError:
        """Make an error that tells what is wrong and where.

        Args:
            error: What was raised.
            step: The step of the build that it happened in, if there is one.

        Returns:
            The error to raise instead.
        """
        where = self.__line_of(error)
        told = str(self) + (" (" + where + ")" if where else "") + (", in " + step if step else "") + ": "
        if isinstance(error, ModuleNotFoundError):
            needed = str(error.name).split(".")[0]
            return ValueError(told + "it needs the module " + needed + ". Install it too, for example with uvx --with "
                              + needed + " ssss")
        is_a_message = type(error) is ValueError and str(error)
        return ValueError(told + ("" if is_a_message else type(error).__name__ + ": ") + str(error))

    def guard(self, function, step=""):
        """Make a function tell where its mistakes are.

        Args:
            function: A function of the plugin.
            step: The step of the build that it is for, if there is one.

        Returns:
            A function that does the same, but raises ``ValueError`` for every error. The message has the plugin, the file and
            the line.
        """
        @functools.wraps(function)
        def guarded(*arguments, **named):
            """Call the function of the plugin.

            Args:
                *arguments: What it gets.
                **named: What it gets by name.

            Returns:
                What it returns.

            Raises:
                ValueError: If it raises anything.
            """
            try:
                return function(*arguments, **named)
            except Exception as e:
                raise self.mistake(e, step) from e
        return guarded

    def __line_of(self, error):
        """Find the line in the plugin that an error comes from.

        Args:
            error: The error.

        Returns:
            The file and the line, such as ``gallery.py, line 3``. Empty if the error doesn't come from the plugin.
        """
        if isinstance(error, SyntaxError) and error.filename:
            return Path(error.filename).name + ", line " + str(error.lineno)
        root = self.__place if self.__place.is_dir() else self.__place.parent
        lines = [Path(frame.filename).relative_to(root).as_posix() + ", line " + str(frame.lineno)
                 for frame in traceback.extract_tb(error.__traceback__) if Path(frame.filename).is_relative_to(self.__place)]
        return lines[-1] if lines else ""
