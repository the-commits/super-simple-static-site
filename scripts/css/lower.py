# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import re

import lightningcss


def lower(css, browsers) -> str:
    """The same stylesheet, minified, with everything the browsers lack written in an older way."""
    lowered = lightningcss.process_stylesheet(css, browsers_list=browsers, minify=True)
    return "/*! Rewritten for " + ", ".join(browsers) + " */\n" + _in_ascii(lowered)


def _in_ascii(css) -> str:
    return re.sub(r"[^\x00-\x7f]", _escape, css)


def _escape(character) -> str:
    return "\\" + format(ord(character.group()), "x") + " "
