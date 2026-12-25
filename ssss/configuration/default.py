# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Where a new site gets its settings."""

from pathlib import Path

from ssss.common.application import application_name
from ssss.common.fs import get_current_directory
from ssss.common.fs.file import application_config_file_extension


def config_file_path() -> Path:
    """Name the file with settings that ``--init`` and ``--scaffold`` make when ``--config`` names no other.

    Returns:
        The path of ``ssss.yml`` in the directory where ssss is run. The file may not exist.
    """
    ext = application_config_file_extension()[0]
    file_name = application_name()
    return Path(get_current_directory(), file_name).with_suffix(ext)
