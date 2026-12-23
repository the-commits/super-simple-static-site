# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import subprocess


def read_text(binary, url) -> str:
    """A page the way a text browser shows it."""
    return subprocess.run([binary, "-dump", "-nolist", url], capture_output=True, text=True, check=True).stdout
