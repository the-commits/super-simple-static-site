# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import quote


def pages(directory) -> list[str]:
    """The addresses of all pages in a built site."""
    files = filter(Path.is_file, Path(directory).glob("**/*.html"))
    names = ("/" + page.relative_to(directory).as_posix() for page in files)
    return sorted(quote(name.removesuffix("index.html") if name.endswith("/index.html") else name) for name in names)


class _Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_error(self, code, *args, **kwargs):
        # Browsers ask for this file on their own, whatever the page says.
        if self.path != "/favicon.ico":
            self.server.missing.append(self.path)
        super().send_error(code, *args, **kwargs)


class _Site(ThreadingHTTPServer):
    def __init__(self, directory):
        super().__init__(("127.0.0.1", 0), partial(_Handler, directory=str(directory)))
        self.missing = []
        self.url = "http://127.0.0.1:" + str(self.server_address[1])


@contextmanager
def serve(directory):
    """A built site on this computer only: its ``url``, and the ``missing`` files that were asked for."""
    with _Site(directory) as site:
        Thread(target=site.serve_forever, daemon=True).start()
        try:
            yield site
        finally:
            site.shutdown()
