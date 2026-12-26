# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""The little of WebSocket (RFC 6455) that is needed to tell a browser something."""

from base64 import b64encode
from hashlib import sha1

TEXT, END, PING, PONG = 1, 8, 9, 10
KNOWN_BY_ALL = b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
LAST_PART = MASKED = 128
LONGEST = 125


def accepted(key) -> str:
    """Answer the key that a browser sends when it connects, to show that the server knows WebSocket.

    Args:
        key: The header ``Sec-WebSocket-Key``.

    Returns:
        The header ``Sec-WebSocket-Accept``.
    """
    return b64encode(sha1(key.encode("latin-1") + KNOWN_BY_ALL, usedforsecurity=False).digest()).decode("ascii")


def frame(content, kind=TEXT) -> bytes:
    r"""Pack a message for the browser.

    Args:
        content: The message, as text or bytes. At most 125 letters, all of them in ASCII if it is a text.
        kind: ``TEXT``, ``END`` or ``PONG``.

    Returns:
        The bytes to send.

    Example:
        >>> frame("reload")
        b'\x81\x06reload'
    """
    content = content.encode("ascii") if isinstance(content, str) else content
    return bytes([LAST_PART | kind, len(content)]) + content


def read_frame(file) -> tuple[int, bytes]:
    """Wait for a message from the browser.

    Args:
        file: The connection, to read bytes from.

    Returns:
        The kind and the content. ``END`` if the connection is closed, and also if the message is longer than one that ssss
        understands, or isn't masked as the standard says.
    """
    start = file.read(2)
    if len(start) < 2 or start[1] < MASKED or start[1] - MASKED > LONGEST:
        return END, b""
    mask, content = file.read(4), file.read(start[1] - MASKED)
    return start[0] & 15, bytes(letter ^ mask[at % 4] for at, letter in enumerate(content))
