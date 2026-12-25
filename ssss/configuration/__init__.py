# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Read the command line and ``ssss.yml``, refuse what can't be used, and start new sites."""

from .application import Application
from .default import config_file_path
