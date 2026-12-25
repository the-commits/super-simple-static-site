# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Which files in the source directory are the source, and which only lie there."""

import logging
import os

from ssss.common.fs.directory import MARK_OF_BUILD, holds, is_marked_as_build

logger = logging.getLogger(__name__)


def names_outside(names, searchpath, places) -> list[str]:
    """Leave out the files that aren't source files, although they are in the source directory.

    Without this, a build in the source directory would be built into the next one.

    Args:
        names: The files, counted from the source.
        searchpath: The source directory.
        places: The full paths of what isn't source: the output, the settings, and the older file with dates. Those that are
            outside the source directory don't matter.

    Returns:
        The other files, in the same order. Older builds that are left in the source are left out too, with a warning.
    """
    inside = [place for place in places if holds(searchpath, place)]
    outside = _outside(names, searchpath, inside)
    return _outside(outside, searchpath, _old_builds(outside, searchpath))


def _outside(names, searchpath, places) -> list[str]:
    """Leave out the files that are in certain places.

    Args:
        names: The files, counted from the source.
        searchpath: The source directory.
        places: The full paths of files and directories.

    Returns:
        The other files, in the same order.
    """
    return [name for name in names if not any(holds(place, os.path.join(searchpath, name)) for place in places)]


def _old_builds(names, searchpath) -> list[str]:
    """Find directories in the source that ssss has built, and warn about each.

    Args:
        names: The files, counted from the source.
        searchpath: The source directory.

    Returns:
        The paths of the directories. The source directory itself is never one of them, whatever it holds.
    """
    marked = [os.path.dirname(name) for name in names if os.path.basename(name) == MARK_OF_BUILD]
    builds = [name for name in marked if name and is_marked_as_build(os.path.join(searchpath, name))]
    for build in builds:
        logger.warning("Skipping %s in the source, because ssss built it. Delete it if it isn't used", build)
    return [os.path.join(searchpath, build) for build in builds]
