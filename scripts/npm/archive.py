# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import io
import tarfile


def read_packaged_file(archive, name) -> bytes:
    """One file from an npm package, which keeps its files in package/."""
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as package:
        try:
            content = package.extractfile("package/" + name)
        except KeyError:
            content = None
        if content is None:
            raise ValueError("the package has no file " + name)
        return content.read()
