# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import json
from urllib.request import urlopen


def fetch(url) -> bytes:
    with urlopen(url) as response:
        return response.read()


def read_distribution(registry, package, version) -> dict:
    """The download URL and checksum a registry gives for one version of a package."""
    return json.loads(fetch("/".join((registry.rstrip("/"), package, version))))["dist"]
