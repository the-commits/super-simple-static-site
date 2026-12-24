# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import argparse

from ssss.common.application import application_description, application_name, application_version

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
    "--agent-ready": "(beta) Also write what AI agents look for: Markdown copies of the pages and a skill",
}


def read_arguments(given=None) -> argparse.Namespace:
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
    arguments = parser.parse_args(given)
    if arguments.convert_dates and arguments.read_only:
        parser.error("--convert-dates writes in the pages, so it can't be used with --read-only")
    return arguments


def _add_switches(parser, switches):
    for name, purpose in switches.items():
        parser.add_argument(name, action="store_true", help=purpose)
