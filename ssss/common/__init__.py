# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""What every part of ssss may use: default values, files and directories, front matter, dates and questions.

It uses no other part of ssss itself.
"""

from .application import variables
from .fs import directory
from .md import info
