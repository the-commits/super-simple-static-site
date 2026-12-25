# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Rewrite CSS that older browsers don't understand."""

import re

import lightningcss


def lower(css, browsers) -> str:
    """Rewrite a stylesheet for certain browsers, and make it small.

    Args:
        css: The stylesheet.
        browsers: The browsers that must understand it, as in a browserslist file.

    Returns:
        The new stylesheet. It starts with a comment that says for which browsers it is, and has only ASCII letters.

    Raises:
        ValueError: If the stylesheet has an error, or if a browser is unknown.
    """
    lowered = lightningcss.process_stylesheet(css, browsers_list=browsers, minify=True)
    return "/*! Rewritten for " + ", ".join(browsers) + " */\n" + _in_ascii(lowered)


def _in_ascii(css) -> str:
    r"""Write all letters outside ASCII as escapes, so that the stylesheet means the same whatever encoding a page has.

    Args:
        css: The stylesheet.

    Returns:
        The stylesheet with escapes.

    Example:
        >>> print(_in_ascii('p:before{content:"\u00e5a"}'))
        p:before{content:"\e5 a"}
    """
    return re.sub(r"[^\x00-\x7f]", _escape, css)


def _escape(character) -> str:
    """Write one letter as an escape in CSS.

    Args:
        character: What the regular expression found.

    Returns:
        The escape. The space last ends it, so that a letter after it isn't read as a part of it.
    """
    return "\\" + format(ord(character.group()), "x") + " "
