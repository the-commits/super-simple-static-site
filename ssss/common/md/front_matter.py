# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import yaml

from ssss.common.md.info import one_line


def yaml_value(written) -> object:
    try:
        return yaml.safe_load(written) if isinstance(written, str) else written
    except (yaml.YAMLError, ValueError):
        return written


def yes_or_no(written) -> bool | None:
    value = yaml_value(written)
    return value if isinstance(value, bool) else None


def front_matter(values) -> str:
    said = {key: one_line(value) for key, value in values.items() if value}
    return "---\n" + yaml.safe_dump(said, allow_unicode=True, sort_keys=False, width=float("inf")) + "---\n"
