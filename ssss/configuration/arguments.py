# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""The command line of ssss."""

import argparse

from ssss.common.application import application_description, application_name, application_version

USUAL_PORT = 8000
HIGHEST_PORT = 65535
STARTING_A_SITE = {
    "--init": "Create configuration file and site directory structure",
    "--scaffold": "Run --init and write starter template and content files",
}
BUILDING_A_SITE = {
    "--no-seo": "Omit SEO meta tags (og:*, twitter:*, canonical) from the pages",
    "--no-llm": "Omit llms.txt from the build",
    "--no-feed": "Omit RSS feed from the build",
    "--no-sitemap": "Omit sitemap.xml from the build",
    "--read-only": "Build without writing dates in the pages, for a server that builds what others commit",
    "--strict": "Build with --read-only, and end with code 1 if there is a warning, or 3 if Updated can't be checked",
    "--agent-ready": "(beta) Also write what AI agents look for: Markdown copies of the pages and a skill",
}


def read_arguments(given=None) -> argparse.Namespace:
    """Read the command line.

    Args:
        given: The arguments as a list of texts, without the name of the program. ``None`` takes them from the command line.

    Returns:
        What is chosen, with a name for each flag, such as ``no_seo``. A switch that isn't given is False. ``config`` and
        ``customize`` are ``None`` when they aren't given, and ``customize`` is an empty text when it has no name after it.

    Raises:
        SystemExit: After ``--help`` and ``--version``, with code 0. With code 2 and a message if an argument is unknown, or if
            two can't be used together.

    Example:
        >>> chosen = read_arguments(["--no-feed", "--customize"])
        >>> chosen.no_feed, chosen.no_sitemap, chosen.customize, chosen.config
        (True, False, '', None)
    """
    parser = argparse.ArgumentParser(
        prog=application_name(), description=application_description(), epilog=application_version())
    parser.add_argument("-c", "--config", help="Path to configuration file")
    _add_switches(parser, STARTING_A_SITE)
    parser.add_argument(
        "--customize", nargs="?", const="", metavar="FILE",
        help="Copy one of the shared templates or stylesheets to the site, to change it. Without a name: list them")
    parser.add_argument("--convert-dates", action="store_true",
                        help="Move the dates that ssss 3.7.0 kept in ssss.dates.yml to the pages, without building")
    parser.add_argument("-v", "--version", action="version", version=application_version())
    _add_switches(parser, BUILDING_A_SITE)
    parser.add_argument("--serve", nargs="?", type=_port, const=USUAL_PORT, metavar="PORT",
                        help="Show the site in the browser while you write, without building it. The port is "
                             + str(USUAL_PORT) + " if you don't choose one")
    arguments = parser.parse_args(given)
    if arguments.convert_dates and arguments.read_only:
        parser.error("--convert-dates writes in the pages, so it can't be used with --read-only")
    does_something_else = arguments.init or arguments.convert_dates or arguments.customize is not None
    if arguments.strict and (does_something_else or arguments.scaffold or arguments.serve is not None):
        parser.error("--strict checks a build of a finished site, so it can't be used with --scaffold, --init, --customize, "
                     "--convert-dates or --serve")
    if arguments.serve is not None and does_something_else and not arguments.scaffold:
        parser.error("--serve shows a finished site, so it can't be used with --init, --customize or --convert-dates")
    return arguments


def _port(written) -> int:
    """Read the number of a port.

    Args:
        written: What is written after ``--serve``.

    Returns:
        The number. 0 means any port that is free.

    Raises:
        ArgumentTypeError: If it isn't the number of a port.
    """
    if not written.isdecimal() or int(written) > HIGHEST_PORT:
        raise argparse.ArgumentTypeError(written + " is not a port. Choose a number from 0 to " + str(HIGHEST_PORT))
    return int(written)


def _add_switches(parser, switches):
    """Add flags that are either given or not.

    Args:
        parser: The parser that gets them.
        switches: The name of each flag, and what ``--help`` says about it.
    """
    for name, purpose in switches.items():
        parser.add_argument(name, action="store_true", help=purpose)
