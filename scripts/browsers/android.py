# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Reach Chrome on an Android device or emulator, with the program ``adb``."""

import re
import subprocess

CHROME = "com.android.chrome"


def share_port(port):
    """Let the device open a port on this computer as if it was its own, so that it can read the site from ``127.0.0.1``.

    Args:
        port: The number of the port.

    Raises:
        OSError: If ``adb`` isn't installed.
        subprocess.CalledProcessError: If there is no device, or more than one.
    """
    _adb("reverse", "tcp:" + str(port), "tcp:" + str(port))


def chrome_version() -> str:
    """Find which Chrome the device has, since the driver must be for the same version.

    Returns:
        The first number of the version, as text.

    Raises:
        ValueError: If the device has no Chrome.
        OSError: If ``adb`` isn't installed.
        subprocess.CalledProcessError: If there is no device, or more than one.
    """
    found = re.search(r"versionName=(\d+)", _adb("shell", "dumpsys", "package", CHROME))
    if not found:
        raise ValueError("Chrome is not installed on the Android device")
    return found.group(1)


def _adb(*command) -> str:
    """Run ``adb``.

    Args:
        *command: What it shall do.

    Returns:
        What it prints.

    Raises:
        OSError: If it isn't installed.
        subprocess.CalledProcessError: If it fails.
    """
    return subprocess.run(["adb", *command], capture_output=True, text=True, check=True).stdout
