# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import os
from pathlib import Path

from ssss.common.fs.directory import make_empty

FILE_IN_EVERY_BUILD = "robots.txt"


def empty_output(directory):
    if _has_content(directory) and not _is_built_by_ssss(directory):
        raise ValueError("output " + directory + " is emptied before every build, but holds files that ssss did not build. "
                         "Empty it yourself, or give it a directory of its own.")
    make_empty(directory)
    Path(directory, FILE_IN_EVERY_BUILD).touch()


def _has_content(directory) -> bool:
    return any(os.lstat(os.path.join(place, file)).st_size for place, _, files in os.walk(directory) for file in files)


def _is_built_by_ssss(directory) -> bool:
    return os.path.isfile(os.path.join(directory, FILE_IN_EVERY_BUILD))
