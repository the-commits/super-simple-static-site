# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Serve a built site on this computer, and remember which files the pages asked for in vain."""

from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import quote

ASKED_FOR_BY_BROWSERS_THEMSELVES = "/favicon.ico"


def pages(directory) -> list[str]:
    """List the addresses of the pages of a built site.

    Args:
        directory: Where the site is built.

    Returns:
        The addresses from the root of the site, sorted. An index page has the address of its directory. Letters that have a
        meaning in addresses are encoded. Empty if there are no pages.
    """
    files = filter(Path.is_file, Path(directory).glob("**/*.html"))
    names = ("/" + page.relative_to(directory).as_posix() for page in files)
    return sorted(quote(name.removesuffix("index.html") if name.endswith("/index.html") else name) for name in names)


class _Handler(SimpleHTTPRequestHandler):
    """Answers one request from a browser."""

    def log_message(self, *args):
        """Print nothing. A line for each request would hide what the script tells.

        Args:
            *args: What would be printed.
        """
        pass

    def send_error(self, code, *args, **kwargs):
        """Answer that something went wrong, and remember the address in ``missing`` of the server.

        ``/favicon.ico`` isn't remembered, because browsers ask for it even if no page links to it.

        Args:
            code: The code of the answer, such as 404.
            *args: What the usual method takes.
            **kwargs: What the usual method takes by name.
        """
        if self.path != ASKED_FOR_BY_BROWSERS_THEMSELVES:
            self.server.missing.append(self.path)
        super().send_error(code, *args, **kwargs)


class _Site(ThreadingHTTPServer):
    """A server for one site, which only this computer can reach.

    Attributes:
        missing: The addresses that were asked for and couldn't be given, in the order they came.
        url: The address of the server, without a slash last.
    """

    def __init__(self, directory):
        """Take a free port. Nothing is answered until ``serve_forever`` is called.

        Args:
            directory: Where the site is built.
        """
        super().__init__(("127.0.0.1", 0), partial(_Handler, directory=str(directory)))
        self.missing = []
        self.url = "http://127.0.0.1:" + str(self.server_address[1])


@contextmanager
def serve(directory):
    """Serve a site as long as a ``with`` block runs.

    Args:
        directory: Where the site is built.

    Yields:
        The server, with ``url`` and ``missing``.
    """
    with _Site(directory) as site:
        Thread(target=site.serve_forever, daemon=True).start()
        try:
            yield site
        finally:
            site.shutdown()
