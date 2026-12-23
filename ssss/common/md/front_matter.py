# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import yaml


def front_matter(values) -> str:
    """The values that say something, as the YAML block other tools expect at the start of a Markdown file."""
    said = {key: " ".join(value) if isinstance(value, list) else value for key, value in values.items() if value}
    return "---\n" + yaml.safe_dump(said, allow_unicode=True, sort_keys=False, width=float("inf")) + "---\n"
