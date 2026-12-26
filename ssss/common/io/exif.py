# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Read what a camera has written about how a photo is to be turned."""

import struct

ORIENTATION = 0x0112
SHORT_NUMBER = 3
NOT_TURNED = 1


def orientation(exif) -> int:
    """Read how a photo is to be turned.

    Args:
        exif: What the camera has written, from the two letters that tell the order of its bytes. It may be empty or broken.

    Returns:
        A number from 1 to 8. 1 means that it isn't turned, and is also given if nothing is said.
    """
    order = {b"II": "<", b"MM": ">"}.get(exif[:2])
    try:
        return _find(exif, order) if order else NOT_TURNED
    except struct.error:
        return NOT_TURNED


def _find(exif, order) -> int:
    """Go through the first list of what is said.

    Args:
        exif: The same as in ``orientation``.
        order: The order of the bytes, for ``struct``.

    Returns:
        The number. ``struct.error`` is raised if the list ends too early.
    """
    start = struct.unpack_from(order + "I", exif, 4)[0]
    for number in range(struct.unpack_from(order + "H", exif, start)[0]):
        name, kind, value = struct.unpack_from(order + "HH4xH", exif, start + 2 + 12 * number)
        if name == ORIENTATION and kind == SHORT_NUMBER:
            return value if 1 <= value <= 8 else NOT_TURNED
    return NOT_TURNED
