# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Check that a package is the one that the registry describes."""

import base64
import hashlib


def verify_sha512(content, integrity):
    """Refuse a package that isn't what it should be. It does nothing if the package is right.

    Args:
        content: The package, as bytes.
        integrity: The checksums from the registry, with spaces between them. Those that aren't ``sha512`` are ignored. If
            there are several, one that is right is enough.

    Raises:
        ValueError: If the checksum is wrong, or if there is no ``sha512`` to compare with.
    """
    expected = [value.removeprefix("sha512-") for value in integrity.split() if value.startswith("sha512-")]
    if not expected:
        raise ValueError("the registry gives no sha512 checksum")
    if base64.b64encode(hashlib.sha512(content).digest()).decode("ascii") not in expected:
        raise ValueError("the checksum does not match the registry's")
