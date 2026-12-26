# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Know if a person has been warned."""

import logging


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
