# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""A web server for one person: the one who writes the site, on the same computer."""

import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

from ssss.serve.answers import SCRIPT_ADDRESS, Answer, answer, part_of
from ssss.serve.listeners import Listeners
from ssss.serve.websocket import accepted

THIS_COMPUTER = "127.0.0.1"
PORT_OF_THE_WEB = 80
CHANGES_ADDRESS = "/.ssss/changes"
SCRIPT = Path(__file__).with_name("reload.js")


class Server(ThreadingHTTPServer):
    """Shows a preview on this computer only, and tells the open pages when it changes.

    Attributes:
        url: The address to open.
        preview: The ``Preview``. It must be set before the server starts.
        listeners: The ``Listeners``.
    """

    daemon_threads = True
    request_queue_size = 128

    def __init__(self, port):
        """Take the port. Nothing is answered until ``serve_forever``.

        Args:
            port: The number of the port. 0 takes one that is free.

        Raises:
            OSError: If the port is taken, or isn't allowed.
        """
        super().__init__((THIS_COMPUTER, port), _Visitor)
        self.hosts = hosts_at(self.server_port)
        self.url = "http://" + self.hosts[0]
        self.preview = None
        self.listeners = Listeners()

    def handle_error(self, request, client_address):
        """Say nothing when a browser leaves before it has got its answer. Show other errors, which are faults in ssss.

        Args:
            request: The socket.
            client_address: The address of the browser.
        """
        if not isinstance(sys.exc_info()[1], OSError):
            super().handle_error(request, client_address)


def hosts_at(port) -> list[str]:
    """Tell what a browser can call this computer.

    Args:
        port: The number of the port.

    Returns:
        The names with the port. Browsers leave out port 80, so there the names without it come first.
    """
    names = ["localhost", THIS_COMPUTER]
    return (names if port == PORT_OF_THE_WEB else []) + [name + ":" + str(port) for name in names]


class _Visitor(BaseHTTPRequestHandler):
    """Answers one browser."""

    protocol_version = "HTTP/1.1"

    def do_GET(self):
        """Answer with a file, or keep the connection to tell about changes."""
        address = self.path.split("?")[0]
        if not self.__is_welcome():
            self.__send(Answer(403, {}, b""))
        elif address == CHANGES_ADDRESS:
            self.__tell_changes()
        elif address == SCRIPT_ADDRESS:
            self.__send(Answer(200, {"Content-Type": "text/javascript; charset=utf-8"}, SCRIPT.read_bytes()))
        else:
            version = self.server.listeners.version
            found = answer(self.server.preview, unquote(address, errors="surrogateescape"), version)
            self.__send(part_of(found, self.headers["Range"]))

    do_HEAD = do_GET

    def log_message(self, *args):
        """Say nothing about each file that is asked for.

        Args:
            *args: What would be said.
        """

    def __is_welcome(self):
        """Refuse other websites that are open in the same browser. They may link to the preview, but not read it.

        Returns:
            True if the browser asks for itself or for a page of the preview.
        """
        own = [None, *("http://" + host for host in self.server.hosts)]
        is_own = self.headers["Sec-Fetch-Site"] in (None, "same-origin", "none") and self.headers["Origin"] in own
        return self.headers["Host"] in self.server.hosts and (is_own or self.headers["Sec-Fetch-Mode"] == "navigate")

    def __tell_changes(self):
        """Tell a browser about changes, if it asks for it as the standard says."""
        self.close_connection = True
        key = self.headers["Sec-WebSocket-Key"]
        if key:
            self.__keep_open(key)
        else:
            self.__send(Answer(400, {}, b""))

    def __keep_open(self, key):
        """Turn the connection into a WebSocket, and keep it until the browser leaves.

        Args:
            key: What the browser sent, to be answered.
        """
        self.send_response(101)
        for name, value in {"Upgrade": "websocket", "Connection": "Upgrade", "Sec-WebSocket-Accept": accepted(key)}.items():
            self.send_header(name, value)
        self.end_headers()
        self.server.listeners.listen(self.connection, self.rfile, self.path.partition("?")[2])

    def __send(self, found):
        """Send an answer. The browser may keep it, but must ask again before it is used.

        Args:
            found: The ``Answer``.
        """
        self.send_response(found.status)
        always = {"Content-Length": str(len(found.body)), "Cache-Control": "no-cache", "Accept-Ranges": "bytes",
                  "Cross-Origin-Resource-Policy": "same-origin", "X-Content-Type-Options": "nosniff"}
        for name, value in (always | found.headers).items():
            self.send_header(name, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(found.body)
