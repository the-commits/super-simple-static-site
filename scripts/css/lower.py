# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import lightningcss


def lower(css, browsers) -> str:
    """The same stylesheet, minified, with everything the browsers lack written in an older way."""
    lowered = lightningcss.process_stylesheet(css, browsers_list=browsers, minify=True)
    return "/*! Rewritten for " + ", ".join(browsers) + " */\n" + lowered
