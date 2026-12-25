# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Find the ssss that a script shall try."""

from argparse import ArgumentTypeError
from pathlib import Path


def code_of_ssss(directory) -> Path:
    """Read a flag that names a directory with the code of ssss.

    Without the check, and with a path that isn't full, Python would run the installed ssss instead, and the script would say
    that all is well.

    Args:
        directory: What is written after the flag.

    Returns:
        The full path, since ssss is run in another directory.

    Raises:
        ArgumentTypeError: If there is no ``ssss`` with code in the directory.
    """
    if not Path(directory, "ssss/__init__.py").is_file():
        raise ArgumentTypeError(str(directory) + " has no ssss")
    return Path(directory).resolve()
