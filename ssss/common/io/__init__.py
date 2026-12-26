# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""What ssss asks and tells the person at the keyboard, and what it tells browsers about encodings and images."""

from .charset import html_charset
from .image_size import image_size
from .prompt import confirm_overwrite
from .smaller_image import can_make_smaller_images, ending_of_smaller, smaller_image
from .warnings import EachWarningOnce, WarningCounter, warnings_told_in
