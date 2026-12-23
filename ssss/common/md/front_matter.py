# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import yaml

from ssss.common.md.info import one_line


def front_matter(values) -> str:
    said = {key: one_line(value) for key, value in values.items() if value}
    return "---\n" + yaml.safe_dump(said, allow_unicode=True, sort_keys=False, width=float("inf")) + "---\n"
