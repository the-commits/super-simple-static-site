# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import logging

from ssss.common.application import application_name
from ssss.configuration import application
from ssss.generate import site


def main():
    logging.basicConfig(format="%(message)s")
    logging.getLogger(application_name()).setLevel(logging.INFO)

    config = _read_config()
    if not config.only_creates_structure() and not config.only_customizes():
        _build(config)


def _read_config() -> application.Application:
    try:
        return application.Application()
    except FileNotFoundError:
        _stop("No configuration file found.")
    except NotImplementedError:
        _stop("Configuration file is empty.")
    except PermissionError as e:
        _stop(str(e) if e.filename else "No write permission for configuration directory.")
    except (OSError, ValueError) as e:
        _stop(str(e))


def _build(config):
    try:
        site.build(config)
    except (OSError, ValueError) as e:
        _stop(str(e))


def _stop(reason):
    print(reason)
    exit(1)
