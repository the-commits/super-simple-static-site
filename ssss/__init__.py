# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""ssss makes a website from Markdown: the pages in ``site/source`` become HTML in ``site/build``.

The parts, and the order in which they work:

- ``ssss.configuration`` reads the command line and ``ssss.yml``, and starts new sites.
- ``ssss.generate`` builds the site, and writes the sitemap, the feed and the other special files.
- ``ssss.render`` makes the pages from Markdown and templates.
- ``ssss.serve`` shows the site in the browser while it is written.
- ``ssss.common`` has what all of them use.

This is the only place that catches errors, prints them and ends the program. The other parts raise built-in exceptions, with a
message that tells what to do.
"""

import logging

from ssss.common.application import application_name
from ssss.configuration import application
from ssss.generate import site
from ssss.generate.older_dates import convert_dates
from ssss.serve.program import serve


def main():
    """Run the command ``ssss``: read the settings, and build the site unless something else is asked for.

    ``--init`` and ``--customize`` are done when the settings have been read, so nothing is built after them. ``--scaffold``
    always builds, or shows the site if ``--serve`` is given too.

    Raises:
        SystemExit: With code 1 if something goes wrong, after the reason is printed. The command line can also end the
            program, see ``read_arguments``.
    """
    logging.basicConfig(format="%(message)s")
    logging.getLogger(application_name()).setLevel(logging.INFO)

    config = _read_config()
    if config.only_converts_dates():
        _do(convert_dates, config)
    elif config.port() is not None:
        _do(lambda config: serve(config.read_config_again, config.port()), config)
    elif not config.only_creates_structure() and not config.only_customizes():
        _do(site.build, config)


def _read_config() -> application.Application:
    """Read the settings, and stop the program if they can't be used.

    Returns:
        The settings.

    Raises:
        SystemExit: If there are no settings, or something is wrong with them.
    """
    try:
        return application.Application()
    except (OSError, ValueError) as e:
        _stop(str(e))


def _do(work, config):
    """Do some work, and stop the program if it fails.

    Only errors in the site or on the disk are caught: ``OSError`` and ``ValueError``. All others are faults in ssss, and are
    shown with a traceback.

    Args:
        work: The function to call.
        config: The settings, which the function gets.

    Raises:
        SystemExit: If the work fails.
    """
    try:
        work(config)
    except (OSError, ValueError) as e:
        _stop(str(e))


def _stop(reason):
    """Print why ssss can't go on, and end the program.

    The name of a file can have bytes that aren't text. They are printed as escapes, since printing them as they are would
    fail.

    Args:
        reason: The text to print.

    Raises:
        SystemExit: Always, with code 1.
    """
    print(reason.encode("utf-8", "backslashreplace").decode("utf-8"))
    exit(1)
