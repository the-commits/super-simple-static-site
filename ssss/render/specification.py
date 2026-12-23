# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import os
import re
from pathlib import Path

from ssss.render.contract import Specification


class Visible(Specification):
    """No part of the name marks it as partial (``_``) or hidden (``.``)."""

    def is_satisfied_by(self, name):
        return not any(part.startswith(("_", ".")) for part in Path(name).parts)


class Matching(Specification):
    """The name matches a regular expression, from its start."""

    def __init__(self, pattern):
        super().__init__()
        self.__pattern = pattern

    def is_satisfied_by(self, name):
        return re.match(self.__pattern, name) is not None


class Binary(Specification):
    """The file is no text: it starts with a part that has a NUL byte, as images, fonts and archives do."""

    START = 8000
    PDF = b"%PDF-"

    def __init__(self, searchpath, encoding):
        super().__init__()
        self.__searchpath = searchpath
        self.__text_has_nul = b"\0" in "a".encode(encoding)

    def is_satisfied_by(self, name):
        if self.__text_has_nul:
            return False
        with open(os.path.join(self.__searchpath, name), "rb") as file:
            start = file.read(self.START)
        return b"\0" in start or start.startswith(self.PDF)
