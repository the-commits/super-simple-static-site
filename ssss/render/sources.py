# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import logging
import os

from ssss.common.fs.directory import MARK_OF_BUILD, holds, is_marked_as_build

logger = logging.getLogger(__name__)


def names_outside(names, searchpath, places) -> list[str]:
    inside = [place for place in places if holds(searchpath, place)]
    outside = _outside(names, searchpath, inside)
    return _outside(outside, searchpath, _old_builds(outside, searchpath))


def _outside(names, searchpath, places) -> list[str]:
    return [name for name in names if not any(holds(place, os.path.join(searchpath, name)) for place in places)]


def _old_builds(names, searchpath) -> list[str]:
    marked = [os.path.dirname(name) for name in names if os.path.basename(name) == MARK_OF_BUILD]
    builds = [name for name in marked if name and is_marked_as_build(os.path.join(searchpath, name))]
    for build in builds:
        logger.warning("Skipping %s in the source, because ssss built it. Delete it if it isn't used", build)
    return [os.path.join(searchpath, build) for build in builds]
