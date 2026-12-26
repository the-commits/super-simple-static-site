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
import sys

from ssss.common.application import application_name
from ssss.common.io import EachWarningOnce, WarningCounter
from ssss.configuration import application
from ssss.generate import site
from ssss.generate.older_dates import convert_dates
from ssss.serve.program import serve

NOT_CHECKED = 3


def main():
    """Run the command ``ssss``: read the settings, and build the site unless something else is asked for.

    ``--init`` and ``--customize`` are done when the settings have been read, so nothing is built after them. ``--scaffold``
    always builds, or shows the site if ``--serve`` is given too.

    Raises:
        SystemExit: With code 1 if something goes wrong, after the reason is printed. The command line can also end the
            program, see ``read_arguments``, and so can ``--strict``, see ``_judge``.
    """
    logging.basicConfig(format="%(message)s")
    for handler in logging.getLogger().handlers:
        handler.addFilter(EachWarningOnce())
    logging.getLogger(application_name()).setLevel(logging.INFO)
    warnings = WarningCounter()
    logging.getLogger(application_name()).addHandler(warnings)

    config = _read_config()
    if config.only_converts_dates():
        _do(convert_dates, config)
    elif config.port() is not None:
        _do(lambda config: serve(config.read_config_again, config.port()), config)
    elif not config.only_creates_structure() and not config.only_customizes():
        unchecked = _do(site.build, config)
        if config["strict"]:
            _judge(warnings.count, unchecked)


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


def _judge(warnings, unchecked):
    """End the program with a code that tells a build server if a person has to look at the site.

    Args:
        warnings: How many warnings there were.
        unchecked: Why forgotten dates weren't looked for, or an empty text.

    Raises:
        SystemExit: With code 1 if there was a warning, else with code 3 if something couldn't be checked.
    """
    if unchecked:
        _tell("Updated wasn't checked: " + unchecked)
    if warnings:
        _stop("The site is built, but it has " + str(warnings) + (" warning" if warnings == 1 else " warnings"))
    if unchecked:
        exit(NOT_CHECKED)


def _do(work, config) -> object:
    """Do some work, and stop the program if it fails.

    Only errors in the site or on the disk are caught: ``OSError`` and ``ValueError``. All others are faults in ssss, and are
    shown with a traceback.

    Args:
        work: The function to call.
        config: The settings, which the function gets.

    Returns:
        What the function returns.

    Raises:
        SystemExit: If the work fails.
    """
    try:
        return work(config)
    except (OSError, ValueError) as e:
        _stop(str(e))


def _stop(reason):
    """Print why ssss can't go on, and end the program.

    Args:
        reason: The text to print.

    Raises:
        SystemExit: Always, with code 1.
    """
    _tell(reason)
    exit(1)


def _tell(text):
    """Print a text.

    The name of a file can have bytes that aren't text, or letters that the terminal lacks. They are printed as escapes, since
    printing them as they are would fail.

    Args:
        text: The text.
    """
    encoding = sys.stdout.encoding or "utf-8"
    print(text.encode(encoding, "backslashreplace").decode(encoding))
