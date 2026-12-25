# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Read files in a package from npm."""

import io
import tarfile


def read_packaged_file(archive, name) -> bytes:
    """Take one file out of a package. Nothing is unpacked to the disk.

    Args:
        archive: The package, as bytes. It is a compressed archive with everything in the directory ``package``.
        name: The path of the file in the package.

    Returns:
        The content of the file.

    Raises:
        ValueError: If the package has no such file, or if it is a directory.
        tarfile.TarError: If the archive can't be read.
    """
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as package:
        try:
            content = package.extractfile("package/" + name)
        except KeyError:
            content = None
        if content is None:
            raise ValueError("the package has no file " + name)
        return content.read()
