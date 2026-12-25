# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Make images without a library for it."""

import struct
import zlib

SIGNATURE = b"\x89PNG\r\n\x1a\n"
EIGHT_BITS_OF_GREY = (8, 0, 0, 0, 0)


def grey_png(width, height, shade) -> bytes:
    """Make an image in a single shade of grey.

    Args:
        width: The width in pixels, at least 1.
        height: The height in pixels, at least 1.
        shade: How light it is, from 0 for black to 255 for white.

    Returns:
        The content of a PNG file.

    Raises:
        ValueError: If the shade is outside 0 to 255.
    """
    row = b"\0" + bytes([shade]) * width
    header = struct.pack(">IIBBBBB", width, height, *EIGHT_BITS_OF_GREY)
    return SIGNATURE + _chunk(b"IHDR", header) + _chunk(b"IDAT", zlib.compress(row * height)) + _chunk(b"IEND", b"")


def _chunk(kind, content) -> bytes:
    r"""Make one of the parts that a PNG file consists of.

    Args:
        kind: The name of the part, four letters as bytes.
        content: What it holds, as bytes.

    Returns:
        The part: its length, name, content and checksum.

    Example:
        >>> _chunk(b"IEND", b"")
        b'\x00\x00\x00\x00IEND\xaeB`\x82'
    """
    return struct.pack(">I", len(content)) + kind + content + struct.pack(">I", zlib.crc32(kind + content))
