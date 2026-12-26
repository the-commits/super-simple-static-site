# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Read how large an image is. The image itself isn't read, and no other library is needed."""

import struct

from ssss.common.io.exif import orientation

EXIF = b"Exif\0\0"
PNG = b"\x89PNG\r\n\x1a\n"
START_OF_JPEG = b"\xff\xd8"
MARKERS_WITH_SIZE = {bytes([marker]) for marker in range(0xc0, 0xd0)} - {b"\xc4", b"\xc8", b"\xcc"}
MARKER_OF_EXIF = b"\xe1"
MARKER_OF_CONTENT = b"\xda"
MARKERS_TO_READ = {*MARKERS_WITH_SIZE, MARKER_OF_EXIF}
ON_ITS_SIDE = (5, 6, 7, 8)
LONGEST_BEGINNING = 32


def image_size(path) -> tuple[int, int] | None:
    """Read the size of a PNG, JPEG, GIF or WebP image, as browsers show it.

    Args:
        path: The file.

    Returns:
        The width and the height in pixels. A photo that is stored on its side has the size that it has after it is turned.
        ``None`` for other files, for broken ones, and for a PNG or WebP that is turned.

    Raises:
        OSError: If the file can't be read.
    """
    with open(path, "rb") as file:
        beginning = file.read(LONGEST_BEGINNING)
        read = next((read for start, read in KINDS.items() if beginning.startswith(start)), None)
        try:
            size = read(file, beginning) if read else None
        except struct.error:
            return None
    return size if size and all(size) else None


def _size_of_png(file, beginning) -> tuple[int, int] | None:
    """Read the size of a PNG image.

    Args:
        file: The open file.
        beginning: Its first bytes.

    Returns:
        The width and the height, or ``None`` if the file is broken, or turned when it is shown.
    """
    if beginning[12:16] != b"IHDR":
        return None
    return None if _is_turned(part_of_png(file, b"eXIf")) else struct.unpack_from(">II", beginning, 16)


def _size_of_gif(_, beginning) -> tuple[int, int]:
    """Read the size of a GIF image.

    Args:
        _: The open file. It isn't needed.
        beginning: Its first bytes.

    Returns:
        The width and the height.
    """
    return struct.unpack_from("<HH", beginning, 6)


def _size_of_webp(file, beginning) -> tuple[int, int] | None:
    """Read the size of a WebP image.

    Args:
        file: The open file.
        beginning: Its first bytes.

    Returns:
        The width and the height, or ``None`` if it is another kind of file, or turned when it is shown.
    """
    kind = beginning[8:16]
    if kind == b"WEBPVP8 ":
        width, height = struct.unpack_from("<HH", beginning, 26)
        return width & 0x3fff, height & 0x3fff
    if kind == b"WEBPVP8L":
        both = struct.unpack_from("<I", beginning, 21)[0]
        return (both & 0x3fff) + 1, (both >> 14 & 0x3fff) + 1
    if kind != b"WEBPVP8X" or _is_turned(_part(file, len(b"RIFFsizeWEBP"), b"EXIF", _head_in_webp).removeprefix(EXIF)):
        return None
    width, width_above, height, height_above = struct.unpack_from("<HBHB", beginning, 24)
    return (width_above << 16 | width) + 1, (height_above << 16 | height) + 1


def _size_of_jpeg(file, _) -> tuple[int, int] | None:
    """Go through the parts of a JPEG image until its content begins.

    Args:
        file: The open file.
        _: Its first bytes. They aren't needed.

    Returns:
        The width and the height, or ``None`` if they aren't told.
    """
    size = about = None
    file.seek(len(START_OF_JPEG))
    while file.read(1) == b"\xff":
        marker = file.read(1)
        while marker == b"\xff":
            marker = file.read(1)
        length = int.from_bytes(file.read(2)) - 2
        if marker == MARKER_OF_CONTENT or length < 0:
            break
        content = file.read(length) if marker in MARKERS_TO_READ else file.seek(length, 1)
        if marker in MARKERS_WITH_SIZE:
            size = struct.unpack_from(">HH", content, 1)
        elif marker == MARKER_OF_EXIF and content.startswith(EXIF):
            about = about or content.removeprefix(EXIF)
    if not size:
        return None
    height, width = size
    return (height, width) if orientation(about or b"") in ON_ITS_SIDE else (width, height)


def part_of_png(file, name) -> bytes:
    """Read a part of a PNG image.

    Args:
        file: The open file.
        name: The name of the part, such as ``b"gAMA"``.

    Returns:
        What the part holds. Empty if there is none.
    """
    return _part(file, len(PNG), name, _head_in_png)


def _part(file, start, wanted, read_head) -> bytes:
    """Find a part of a file that is made of parts, each with a name and a length.

    Args:
        file: The open file.
        start: Where the first part begins.
        wanted: The name of the part.
        read_head: A function that takes the first eight bytes of a part. It gives the name, the length of what the part holds,
            and how many bytes come after that.

    Returns:
        What the part holds. Empty if there is none.
    """
    file.seek(start)
    while len(head := file.read(8)) == 8:
        name, length, rest = read_head(head)
        if name == wanted:
            return file.read(length)
        file.seek(length + rest, 1)
    return b""


def _head_in_png(head) -> tuple[bytes, int, int]:
    """Read the beginning of a part of a PNG image.

    Args:
        head: The first eight bytes.

    Returns:
        The name, the length, and the length of the checksum that comes after.
    """
    return head[4:], int.from_bytes(head[:4], "big"), 4


def _head_in_webp(head) -> tuple[bytes, int, int]:
    """Read the beginning of a part of a WebP image.

    Args:
        head: The first eight bytes.

    Returns:
        The name, the length, and 1 if a byte is added to make the length even.
    """
    length = int.from_bytes(head[4:], "little")
    return head[:4], length, length % 2


def _is_turned(exif) -> bool:
    """Tell if an image is turned or mirrored when it is shown.

    Args:
        exif: What the camera has written about it. It may be empty.

    Returns:
        True if it is.
    """
    return orientation(exif) != 1


KINDS = {START_OF_JPEG: _size_of_jpeg, PNG: _size_of_png, b"GIF87a": _size_of_gif, b"GIF89a": _size_of_gif,
         b"RIFF": _size_of_webp}
