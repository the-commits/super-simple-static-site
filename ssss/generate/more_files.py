# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Write the files that plugins add to a site."""

import logging
from copy import deepcopy

logger = logging.getLogger(__name__)


def write_more_files(makers, pages, output):
    """Write the files of each plugin. One that is there already is kept, with a warning.

    Args:
        makers: Pairs of an ``Origin``, and a function that takes the pages and gives a text or bytes for each path.
        pages: The pages of the site, as in ``built_pages``.
        output: The ``Output`` to write to.

    Raises:
        ValueError: If a plugin has a mistake.
        OSError: If a file can't be written.
    """
    for origin, make in makers:
        for name, content in make(deepcopy(pages)).items():
            if output.has(name):
                logger.warning("%s: %s is there already, and is kept", origin, name)
            else:
                output.write_as_given(name, content)
