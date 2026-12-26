# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""``ssss --serve``: show the site, and show it again when something is saved."""

import logging
import os
import signal
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from ssss.common.application import application_name
from ssss.configuration.arguments import HIGHEST_PORT, USUAL_PORT
from ssss.configuration.plugins import directory_of_plugins
from ssss.generate.committed import Committed
from ssss.serve.preview import Preview
from ssss.serve.server import Server
from ssss.serve.watcher import Watcher

LOOKS_EVERY = 0.05
LOOKS_AGAIN_AFTER = 0.02
SHARE_OF_THE_TIME = 10
FIRST_PORT_FOR_EVERYONE = 1024
WAYS_TO_STOP = [getattr(signal, name) for name in ("SIGTERM", "SIGHUP") if hasattr(signal, name)]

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
        config = server.preview.config
        commits = Committed(config["searchpath"], config["encoding"], config["rules"][0].is_satisfied_by).log()
        watcher = Watcher(lambda: _places(server.preview.config, commits))
        Thread(target=_watch, args=(watcher, server), daemon=True).start()
        logger.info("The site is shown at %s until you press Ctrl+C", server.url)
        _tell_only_warnings()
        _stop_in_the_same_way_as_with_ctrl_c()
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
                         + str(another_port(port))) from e


def another_port(port) -> int:
    """Suggest a port in place of one that can't be used.

    Args:
        port: The one that can't be used.

    Returns:
        The next one, if everyone may use it.
    """
    return port + 1 if FIRST_PORT_FOR_EVERYONE <= port < HIGHEST_PORT else USUAL_PORT


def _stop_in_the_same_way_as_with_ctrl_c():
    """Clean up also when another program stops ssss, or the terminal is closed. What is ignored, as with nohup, stays so."""
    for way in WAYS_TO_STOP:
        if signal.getsignal(way) != signal.SIG_IGN:
            signal.signal(way, signal.default_int_handler)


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


def _places(config, commits) -> tuple[list, list, bool]:
    """Tell where to look for changes.

    Args:
        config: The settings of the build.
        commits: The file that git changes for each commit, in a list. The date of a post can depend on the last commit.

    Returns:
        The source, the settings, that file and the plugins, then what is left out: the output, and the code that Python
        compiles. Last whether links to directories are followed. The plugins are there also when none is used, since a mistake
        in the first one must be possible to correct.
    """
    output, *settings = config["not_sources"]
    plugins = directory_of_plugins(settings[0])
    left_out = [output, os.path.join(plugins, "__pycache__")]
    return [config["searchpath"], *settings, *commits, plugins], left_out, config["followlinks"]


def _watch(watcher, server):
    """Look for changes for as long as the program runs, and tell the browsers.

    It takes at most a tenth of the time of a processor. The time when it waits for the pages to be made isn't counted, so that
    the next change is noticed at once.

    Args:
        watcher: The ``Watcher``.
        server: The ``Server``.
    """
    while True:
        started = time.thread_time()
        changes = watcher.changes()
        took = time.thread_time() - started
        if changes:
            what_to_do = "styles" if all(path.endswith(".css") for path in changes) else "reload"
            source = server.preview.config["searchpath"]
            server.preview.forget(sorted(_name_in(source, path) for path in changes), what_to_do)
            server.listeners.tell(what_to_do)
        time.sleep(max(LOOKS_AGAIN_AFTER, took) if watcher.is_settling else max(LOOKS_EVERY, SHARE_OF_THE_TIME * took))


def _name_in(source, path) -> str:
    """Name a file as others know it.

    Args:
        source: The source directory.
        path: The full path of the file.

    Returns:
        Its path in the source, with slashes. A file that is somewhere else, such as the settings, has only its name.

    Example:
        >>> _name_in("/site/source", "/site/source/blog/tea.md"), _name_in("/site/source", "/site/ssss.yml")
        ('blog/tea.md', 'ssss.yml')
    """
    file = Path(path)
    return file.relative_to(source).as_posix() if file.is_relative_to(source) else file.name


def _tell_only_warnings():
    """Print only warnings from now on, since the settings are read again after every change."""
    logging.getLogger(application_name()).setLevel(logging.WARNING)
