# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import base64
import hashlib


def verify_sha512(content, integrity):
    """Raises ValueError unless one of the npm integrity values is the sha512 of the content."""
    expected = [value.removeprefix("sha512-") for value in integrity.split() if value.startswith("sha512-")]
    if not expected:
        raise ValueError("the registry gives no sha512 checksum")
    if base64.b64encode(hashlib.sha512(content).digest()).decode("ascii") not in expected:
        raise ValueError("the checksum does not match the registry's")
