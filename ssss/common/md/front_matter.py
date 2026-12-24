# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import markdown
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


def header_and_body(text) -> tuple[str, str]:
    lines = text.splitlines(keepends=True)
    length = _length_of_header([line.rstrip("\r\n") for line in lines])
    while length < len(lines) and length and not lines[length].strip():
        length += 1
    return "".join(lines[:length]), "".join(lines[length:])


def without_front_matter(text) -> str:
    lines = text.split("\n")
    return "\n".join(lines[_length_of_header(lines):]).strip("\n") + "\n"


def _length_of_header(lines) -> int:
    md = markdown.Markdown(extensions=["meta"])
    return len(lines) - len(md.preprocessors["meta"].run([line.expandtabs(md.tab_length) for line in lines]))
