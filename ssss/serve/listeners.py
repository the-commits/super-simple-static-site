# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""The browsers that want to know when the site changes."""

from secrets import token_hex
from threading import Lock

from ssss.serve.websocket import END, PING, PONG, frame, read_frame


class Listeners:
    """Tells every open page when the site has changed.

    Attributes:
        version: A name for the site as it is now. It is another one after each change, and each time ssss is started.
    """

    def __init__(self):
        """Start without any browsers."""
        self.version = token_hex(4)
        self.__connections = set()
        self.__lock = Lock()

    def tell(self, what):
        """Give the site a new version, and tell all browsers.

        Args:
            what: ``styles`` if only stylesheets have changed, else ``reload``.
        """
        with self.__lock:
            self.version = token_hex(4)
            for connection in list(self.__connections):
                self.__send(connection, frame(what + " " + self.version))

    def listen(self, connection, file, version):
        """Keep a browser informed until it leaves. A page that was made before the last change is told at once.

        Args:
            connection: The socket.
            file: The same connection, to read from.
            version: The version that the page was made from.
        """
        with self.__lock:
            self.__connections.add(connection)
            if version != self.version:
                self.__send(connection, frame("reload " + self.version))
        kind = None
        while kind != END:
            kind, content = _next_message(file)
            if kind in (END, PING):
                with self.__lock:
                    self.__send(connection, frame(content, PONG if kind == PING else END))
        with self.__lock:
            self.__connections.discard(connection)

    def __send(self, connection, message):
        """Send to one browser. If it is gone, it is forgotten.

        Args:
            connection: The socket.
            message: The bytes.
        """
        try:
            connection.sendall(message)
        except OSError:
            self.__connections.discard(connection)


def _next_message(file) -> tuple[int, bytes]:
    """Wait for a message from a browser.

    Args:
        file: The connection, to read from.

    Returns:
        The kind and the content. ``END`` also if the connection is broken.
    """
    try:
        return read_frame(file)
    except OSError:
        return END, b""
