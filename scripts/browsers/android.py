# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import re
import subprocess

CHROME = "com.android.chrome"


def share_port(port):
    """Let the connected phone or emulator open a port on this computer as its own."""
    _adb("reverse", "tcp:" + str(port), "tcp:" + str(port))


def chrome_version() -> str:
    """The major version of Chrome on the connected phone or emulator."""
    found = re.search(r"versionName=(\d+)", _adb("shell", "dumpsys", "package", CHROME))
    if not found:
        raise ValueError("Chrome is not installed on the Android device")
    return found.group(1)


def _adb(*command) -> str:
    return subprocess.run(["adb", *command], capture_output=True, text=True, check=True).stdout
