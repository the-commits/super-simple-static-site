# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Warn a person once, and know if it has been done."""

import logging


class EachWarningOnce(logging.Filter):
    """Lets each warning through once, also if it is found again, and everything that isn't a warning every time."""

    def __init__(self):
        """Start without any warnings."""
        super().__init__()
        self.__told = set()

    def filter(self, record):
        """Tell if a message shall be printed.

        Args:
            record: The message.

        Returns:
            False for a warning that has been printed.

        Example:
            >>> warning = logging.makeLogRecord({"msg": "The page has no title", "levelno": logging.WARNING})
            >>> each_once = EachWarningOnce()
            >>> each_once.filter(warning), each_once.filter(warning)
            (True, False)
        """
        is_new = record.levelno < logging.WARNING or record.getMessage() not in self.__told
        self.__told.add(record.getMessage())
        return is_new


class WarningCounter(logging.Handler):
    """Counts the warnings of a logger, without printing them.

    Attributes:
        count: How many there have been.

    Example:
        >>> logger, counter = logging.getLogger("an example"), WarningCounter()
        >>> logger.addHandler(counter)
        >>> logger.propagate = False
        >>> logger.info("Rendering")
        >>> logger.warning("The page has no title")
        >>> counter.count
        1
    """

    def __init__(self):
        """Start from nothing."""
        super().__init__(logging.WARNING)
        self.count = 0

    def emit(self, record):
        """Count a warning.

        Args:
            record: The warning.
        """
        self.count += 1
