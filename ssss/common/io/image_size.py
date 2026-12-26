# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Read how large an image is. Only the beginning of the file is read, and no other library is needed."""

import struct

PNG = b"\x89PNG\r\n\x1a\n"
START_OF_JPEG = b"\xff\xd8"
MARKERS_WITH_SIZE = {*range(0xc0, 0xd0)} - {0xc4, 0xc8, 0xcc}
MARKER_OF_EXIF = 0xe1
MARKER_OF_CONTENT = 0xda
ORIENTATION = 0x0112
ON_ITS_SIDE = (5, 6, 7, 8)
LONGEST_BEGINNING = 32
WEBP_HAS_EXIF = 8


def image_size(path) -> tuple[int, int] | None:
    """Read the size of a PNG, JPEG, GIF or WebP image, as browsers show it.

    Args:
        path: The file.

    Returns:
        The width and the height in pixels. A photo that is stored on its side has the size that it has after it is turned.
        ``None`` for other files, for broken ones, and for a WebP that may be turned.

    Raises:
        OSError: If the file can't be read.
    """
    with open(path, "rb") as file:
        beginning = file.read(LONGEST_BEGINNING)
        try:
            if beginning.startswith(START_OF_JPEG):
                file.seek(len(START_OF_JPEG))
                size = _size_of_jpeg(file)
            else:
                size = _size_in(beginning)
        except (struct.error, IndexError):
            return None
    return size if size and all(size) else None


def _size_in(beginning) -> tuple[int, int] | None:
    """Read the size from the beginning of a file that has it in a fixed place.

    Args:
        beginning: The first bytes.

    Returns:
        The width and the height, or ``None`` if it is another kind of file. ``struct.error`` is raised if it is too short.
    """
    if beginning.startswith(PNG):
        return struct.unpack_from(">II", beginning, 16)
    if beginning.startswith((b"GIF87a", b"GIF89a")):
        return struct.unpack_from("<HH", beginning, 6)
    if beginning.startswith(b"RIFF") and beginning[8:12] == b"WEBP":
        return _size_of_webp(beginning[12:16], beginning)
    return None


def _size_of_webp(kind, beginning) -> tuple[int, int] | None:
    """Read the size of a WebP image.

    Args:
        kind: Which of the three kinds it is.
        beginning: The first bytes of the file.

    Returns:
        The width and the height, or ``None`` if it can't be known.
    """
    if kind == b"VP8 ":
        width, height = struct.unpack_from("<HH", beginning, 26)
        return width & 0x3fff, height & 0x3fff
    if kind == b"VP8L":
        both = struct.unpack_from("<I", beginning, 21)[0]
        return (both & 0x3fff) + 1, (both >> 14 & 0x3fff) + 1
    if kind == b"VP8X" and not beginning[20] & WEBP_HAS_EXIF:
        width, width_above, height, height_above = struct.unpack_from("<HBHB", beginning, 24)
        return (width_above << 16 | width) + 1, (height_above << 16 | height) + 1
    return None


def _size_of_jpeg(file) -> tuple[int, int] | None:
    """Go through the parts of a JPEG image until the one with the size.

    Args:
        file: The open file, after its first two bytes.

    Returns:
        The width and the height, or ``None`` if there is no such part.
    """
    is_on_its_side = False
    while file.read(1) == b"\xff":
        marker = file.read(1)[0]
        while marker == 0xff:
            marker = file.read(1)[0]
        length = struct.unpack(">H", file.read(2))[0] - 2
        if marker == MARKER_OF_CONTENT or length < 0:
            return None
        if marker in MARKERS_WITH_SIZE:
            height, width = struct.unpack_from(">HH", file.read(length), 1)
            return (height, width) if is_on_its_side else (width, height)
        if marker == MARKER_OF_EXIF:
            is_on_its_side = is_on_its_side or _orientation(file.read(length)) in ON_ITS_SIDE
        else:
            file.seek(length, 1)
    return None


def _orientation(exif) -> int:
    """Read how a photo is to be turned.

    Args:
        exif: What the camera has written about the photo.

    Returns:
        A number from 1 to 8. 1 means that it isn't turned, and is also given if nothing is said.
    """
    order = {b"Exif\0\0II": "<", b"Exif\0\0MM": ">"}.get(exif[:8])
    if not order:
        return 1
    try:
        start = 6 + struct.unpack_from(order + "I", exif, 10)[0]
        for number in range(struct.unpack_from(order + "H", exif, start)[0]):
            name, value = struct.unpack_from(order + "H6xH", exif, start + 2 + 12 * number)
            if name == ORIENTATION:
                return value
    except struct.error:
        return 1
    return 1
