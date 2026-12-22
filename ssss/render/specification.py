# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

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
