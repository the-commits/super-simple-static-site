# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import logging

from ssss.common.application import application_name
from ssss.configuration import application
from ssss.generate import site
from ssss.generate.older_dates import convert_dates


def main():
    logging.basicConfig(format="%(message)s")
    logging.getLogger(application_name()).setLevel(logging.INFO)

    config = _read_config()
    if config.only_converts_dates():
        _do(convert_dates, config)
    elif not config.only_creates_structure() and not config.only_customizes():
        _do(site.build, config)


def _read_config() -> application.Application:
    try:
        return application.Application()
    except (OSError, ValueError) as e:
        _stop(str(e))


def _do(work, config):
    try:
        work(config)
    except (OSError, ValueError) as e:
        _stop(str(e))


def _stop(reason):
    print(reason.encode("utf-8", "backslashreplace").decode("utf-8"))
    exit(1)
