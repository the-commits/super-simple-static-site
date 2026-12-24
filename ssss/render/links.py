# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import posixpath
import re

from ssss.common.application.variables import application_default_output_extension
from ssss.common.fs.directory import files_of_build

MARKUP = re.compile(r"<(style|script)\b.*?</\1>|<[^<>]+>", re.DOTALL | re.IGNORECASE)
STYLESHEET_ADDRESS = re.compile(r"""["'(=]\s*([^"'()\s<>=]+\.css)(?=["')\s>?#])""")


def stylesheets_linked_from_page(html, directory) -> set[str]:
    return stylesheets_linked_from_stylesheet(" ".join(found.group() for found in MARKUP.finditer(html)), directory)


def stylesheets_linked_from_stylesheet(css, directory) -> set[str]:
    addresses = set(STYLESHEET_ADDRESS.findall(css))
    return addresses | {posixpath.normpath(posixpath.join(directory, address)) for address in addresses}


def stylesheets_linked_from_build(directory, encoding) -> set[str]:
    return _linked_from(directory, "*" + application_default_output_extension(), stylesheets_linked_from_page, encoding) \
        | _linked_from(directory, "*.css", stylesheets_linked_from_stylesheet, encoding)


def _linked_from(directory, files, find, encoding) -> set[str]:
    return {link for file in files_of_build(directory, files)
            for link in find(file.read_text(encoding=encoding, errors="replace"),
                             file.relative_to(directory).parent.as_posix())}


def is_linked(name, links) -> bool:
    return any(("/" + link).endswith("/" + name) for link in links)
