# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Write the files that plugins add to a site."""

import logging
from copy import deepcopy

from ssss.common.application.variables import shared_static_files
from ssss.render.value import Name

logger = logging.getLogger(__name__)


def write_more_files(makers, pages, output):
    """Write the files of each plugin. One that is there already is kept, with a warning.

    A stylesheet of ssss counts as there, also when no page links to it and it isn't written.

    Args:
        makers: Pairs of an ``Origin``, and a function that takes the pages and gives a text or bytes for each path.
        pages: The pages of the site, as in ``built_pages``.
        output: The ``Output`` to write to.

    Raises:
        ValueError: If a plugin has a mistake, or if a file can't be written.
    """
    for origin, make in makers:
        for name, content in make(deepcopy(pages)).items():
            if output.has(name) or name in shared_static_files():
                logger.warning("%s: %s is there already, and is kept", origin, name)
            else:
                _write(name, content, origin, output)


def _write(name, content, origin, output):
    """Write one file.

    Args:
        name: The path in the built site.
        content: The text, which goes through the step ``write``, or the bytes.
        origin: The ``Origin`` of the plugin.
        output: The ``Output`` to write to.

    Raises:
        ValueError: If the file can't be written.
    """
    try:
        if isinstance(content, str):
            output.write(Name(name), lambda: content)
        else:
            output.write_bytes(Name(name), content)
    except (OSError, ValueError) as e:
        raise ValueError(str(origin) + ": " + name + ": " + str(e)) from e
