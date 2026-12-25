# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""The names of encodings, as browsers know them.

Python and browsers have different names for some encodings. A browser that doesn't know the name on a page has to guess, and
can show the wrong letters.
"""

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
    """Give the name of an encoding that a page can have in ``<meta charset>``.

    Args:
        encoding: The name of an encoding in Python, in any spelling that Python knows.

    Returns:
        The name for browsers, in small letters.

    Raises:
        LookupError: If Python doesn't know the encoding.

    Example:
        >>> html_charset("utf8"), html_charset("utf-8-sig"), html_charset("mac_roman")
        ('utf-8', 'utf-8', 'macintosh')
    """
    name = codecs.lookup(encoding).name.replace("_", "-")
    return UNKNOWN_TO_BROWSERS.get(name, name)
