# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""What ssss asks and tells the person at the keyboard, and what it tells browsers about encodings."""

from .charset import html_charset
from .prompt import confirm_overwrite
from .warnings import EachWarningOnce, WarningCounter, warnings_told_to
