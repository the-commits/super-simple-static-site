# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import logging

from ssss.common.application import application_name
from ssss.configuration import application
from ssss.generate import site


def main():
    logging.basicConfig(format="%(message)s")
    logging.getLogger(application_name()).setLevel(logging.INFO)

    __ssss_config__ = None
    try:
        __ssss_config__ = application.Application()
    except FileNotFoundError:
        print("No configuration file found.")
        exit(1)
    except NotImplementedError:
        print("Configuration file is empty.")
        exit(1)
    except PermissionError as e:
        print(str(e) if e.filename else "No write permission for configuration directory.")
        exit(1)
    except (OSError, ValueError) as e:
        print(str(e))
        exit(1)

    if __ssss_config__.only_creates_structure() or __ssss_config__.only_customizes():
        return

    try:
        site.build(__ssss_config__)
    except (OSError, ValueError) as e:
        print(str(e))
        exit(1)
