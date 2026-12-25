# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Files and directories: find the settings, empty the output and save pages safely."""

from .directory import (
    make_empty,
    have_write_permission,
    get_user_home_directory,
    get_user_config_directory,
    get_current_directory,
)

from .file import find_config
