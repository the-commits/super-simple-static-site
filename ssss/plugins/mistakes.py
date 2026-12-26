# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Tell mistakes in plugins with the name of the plugin, the file and the line."""

import functools
import traceback
from pathlib import Path
from types import GeneratorType

INSTALLED = "ssss_"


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

    def mistake(self, error, step="", where="") -> ValueError:
        """Make an error that tells what is wrong and where.

        Args:
            error: What was raised.
            step: The step of the build that it happened in, if there is one.
            where: The place to tell if the error comes from no line in the plugin.

        Returns:
            The error to raise instead.
        """
        where = self.line_of(error) or where
        told = str(self) + (" (" + where + ")" if where else "") + (", in " + step if step else "") + ": "
        if isinstance(error, ModuleNotFoundError):
            return ValueError(told + _what_is_missing(str(error.name)))
        is_a_message = type(error) is ValueError and str(error)
        return ValueError(told + ("" if is_a_message else type(error).__name__ + ": ") + str(error))

    def guard(self, function, step=""):
        """Make a function tell where its mistakes are.

        Args:
            function: A function of the plugin.
            step: The step of the build that it is for, if there is one.

        Returns:
            A function that does the same, but raises ``ValueError`` for every error, also if the plugin wants to end the
            program. Otherwise half a site could look like a whole one. The message has the plugin, the file and the line.
        """
        def items(generator):
            """Take what a generator gives, one at a time.

            Args:
                generator: What the function of the plugin returned.

            Yields:
                Each item.

            Raises:
                ValueError: If the generator raises anything.
            """
            try:
                yield from generator
            except (Exception, SystemExit) as e:
                raise self.mistake(e, step, self.__start_of(function)) from e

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
                value = function(*arguments, **named)
            except (Exception, SystemExit) as e:
                raise self.mistake(e, step, self.__start_of(function)) from e
            return items(value) if isinstance(value, GeneratorType) else value
        return guarded

    def line_of(self, error) -> str:
        """Find the line in the plugin that an error comes from.

        Args:
            error: The error.

        Returns:
            The file and the line, such as ``gallery.py, line 3``. Empty if the error doesn't come from the plugin.
        """
        if isinstance(error, SyntaxError) and error.filename:
            return Path(error.filename).name + ", line " + str(error.lineno)
        lines = [self.__named(frame.filename, frame.lineno) for frame in traceback.extract_tb(error.__traceback__)]
        return next(filter(None, reversed(lines)), "")

    def __start_of(self, function):
        """Find where a function begins, for errors that come before its first line, such as a missing argument.

        Args:
            function: The function.

        Returns:
            The file and the line. Empty if it isn't written in the plugin.
        """
        code = getattr(function, "__code__", None)
        return self.__named(code.co_filename, code.co_firstlineno) if code else ""

    def __named(self, file, line):
        """Name a line in the plugin.

        Args:
            file: The full path of the file.
            line: The number of the line.

        Returns:
            The file and the line. Empty if the file isn't a part of the plugin.
        """
        root = self.__place if self.__place.is_dir() else self.__place.parent
        is_ours = Path(file).is_relative_to(self.__place)
        return Path(file).relative_to(root).as_posix() + ", line " + str(line) if is_ours else ""


def mistake_in_markdown(origins, error) -> ValueError:
    """Tell which plugin has the extension to Markdown that couldn't convert a page.

    Args:
        origins: The ``Origin`` of each extension. There is at least one.
        error: What was raised.

    Returns:
        The error to raise instead. It names all the plugins if the error comes from code outside them.
    """
    known = [origin for origin in origins if origin.line_of(error)]
    if known:
        return known[0].mistake(error, "an extension to Markdown")
    names = " or ".join(dict.fromkeys(str(origin) for origin in origins))
    return ValueError(names + ", in an extension to Markdown: " + type(error).__name__ + ": " + str(error))


def _what_is_missing(module) -> str:
    """Tell what to do about a module that can't be found.

    Args:
        module: The full name of the module.

    Returns:
        The end of a message. A file that belongs to a plugin is named as a file, since it can't be installed.

    Example:
        >>> _what_is_missing("ssss_plugins_of_the_site.shared.words")
        'it needs shared/words.py, which is missing'
    """
    package, _, rest = module.partition(".")
    if package.startswith(INSTALLED):
        return "it needs " + (rest or package).replace(".", "/") + ".py, which is missing"
    return ("it needs the module " + package + ". Install the package that has it too, for example with "
            "uvx --with NAME-OF-THE-PACKAGE ssss")
