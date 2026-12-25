# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Ask an npm registry about packages."""

import json
from urllib.request import urlopen


def fetch(url) -> bytes:
    """Download something.

    Args:
        url: The full address.

    Returns:
        The content.

    Raises:
        OSError: If it can't be downloaded.
        ValueError: If the address isn't one.
    """
    with urlopen(url) as response:
        return response.read()


def read_distribution(registry, package, version) -> dict:
    """Find where a version of a package can be downloaded.

    Args:
        registry: The address of the registry, with or without a slash last.
        package: The name of the package, such as ``@scope/name``.
        version: The exact version.

    Returns:
        What the registry says about the download: ``tarball``, the address, and usually ``integrity``, the checksums.

    Raises:
        OSError: If the registry can't be reached, or doesn't have the version.
        ValueError: If the answer isn't JSON.
    """
    return json.loads(fetch("/".join((registry.rstrip("/"), package, version))))["dist"]
