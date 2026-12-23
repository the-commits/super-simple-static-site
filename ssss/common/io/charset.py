# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import codecs

UNKNOWN_TO_BROWSERS = {
    "big5hkscs": "big5",
    "cp932": "shift-jis",
    "cp949": "euc-kr",
    "iso2022-jp": "iso-2022-jp",
    "mac-cyrillic": "x-mac-cyrillic",
    "mac-roman": "macintosh",
    "utf-8-sig": "utf-8",
}


def html_charset(encoding) -> str:
    name = codecs.lookup(encoding).name.replace("_", "-")
    return UNKNOWN_TO_BROWSERS.get(name, name)
