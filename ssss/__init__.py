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
    except PermissionError:
        print("No write permission for configuration directory.")
        exit(1)
    except ValueError as e:
        print(str(e))
        exit(1)

    try:
        site.build(__ssss_config__)
    except (FileNotFoundError, ValueError) as e:
        print(str(e))
        exit(1)
