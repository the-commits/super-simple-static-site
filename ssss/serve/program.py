# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""``ssss --serve``: show the site, and show it again when something is saved."""

import logging
import signal
import time
from tempfile import TemporaryDirectory
from threading import Thread

from ssss.common.application import application_name
from ssss.serve.preview import Preview
from ssss.serve.server import Server
from ssss.serve.watcher import Watcher

LOOKS_EVERY = 0.05
LOOKS_AGAIN_AFTER = 0.02
SHARE_OF_THE_TIME = 10

logger = logging.getLogger(__name__)


def serve(read_config, port):
    """Show the site in the browser until the person stops it with Ctrl+C.

    Nothing is written in the site. The files that are made for the browser are in a temporary directory, which is removed.

    Args:
        read_config: A function without arguments that reads the settings of the build, see ``build_config``.
        port: The port to use. 0 takes one that is free.

    Raises:
        OSError: If a file can't be read.
        ValueError: If the port is taken, or a setting can't be used. Later mistakes are shown in the browser instead.
    """
    server = _open(port)
    with server, TemporaryDirectory(prefix=application_name() + "-", ignore_cleanup_errors=True) as directory:
        server.preview = Preview(lambda: _with_url(read_config(), server.url), directory)
        watcher = Watcher(lambda: _places(server.preview.config))
        Thread(target=_watch, args=(watcher, server), daemon=True).start()
        logger.info("The site is shown at %s until you press Ctrl+C", server.url)
        _tell_only_what_is_new()
        signal.signal(signal.SIGTERM, signal.default_int_handler)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            logger.info("Stopped")


def _open(port) -> Server:
    """Take the port.

    Args:
        port: The number of it.

    Returns:
        The server.

    Raises:
        ValueError: If it can't be used. The message says how to choose another one.
    """
    try:
        return Server(port)
    except OSError as e:
        raise ValueError("Port " + str(port) + " can't be used: " + str(e.strerror) + ". Choose another one, such as --serve "
                         + str(port + 1)) from e


def _with_url(config, url) -> dict:
    """Let the site have the address where it is shown, so that its links stay there.

    Args:
        config: The settings of the build.
        url: The address.

    Returns:
        The settings with the other address.
    """
    variables = config["env_globals"]
    return config | {"env_globals": variables | {"url": url, "site": variables["site"] | {"url": url}}}


def _places(config) -> tuple[list, list, bool]:
    """Tell where to look for changes.

    Args:
        config: The settings of the build.

    Returns:
        The source and the settings, then the output, which is left out, and last whether links to directories are followed.
    """
    output, *settings = config["not_sources"]
    return [config["searchpath"], *settings], [output], config["followlinks"]


def _watch(watcher, server):
    """Look for changes for as long as the program runs, and tell the browsers. It takes at most a tenth of the time.

    Args:
        watcher: The ``Watcher``.
        server: The ``Server``.
    """
    while True:
        started = time.perf_counter()
        changes = watcher.changes()
        took = time.perf_counter() - started
        if changes:
            server.preview.forget()
            server.listeners.tell("styles" if all(path.endswith(".css") for path in changes) else "reload")
        time.sleep(max(LOOKS_AGAIN_AFTER, took) if watcher.is_settling else max(LOOKS_EVERY, SHARE_OF_THE_TIME * took))


def _tell_only_what_is_new():
    """Print only warnings from now on, and each of them once, since the settings are read again after every change."""
    logging.getLogger(application_name()).setLevel(logging.WARNING)
    for handler in logging.getLogger().handlers:
        handler.addFilter(_NotToldBefore())


class _NotToldBefore(logging.Filter):
    """Lets each message through once."""

    def __init__(self):
        """Start without any messages."""
        super().__init__()
        self.__told = set()

    def filter(self, record):
        """Tell if a message is new.

        Args:
            record: The message.

        Returns:
            True the first time.
        """
        is_new = record.getMessage() not in self.__told
        self.__told.add(record.getMessage())
        return is_new
