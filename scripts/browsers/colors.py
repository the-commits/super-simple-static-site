# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Find the colors that a page should have, in its stylesheets."""

import re

PROPERTIES = ("--pico-background-color", "--pico-color", "--pico-primary")
VARIABLES = ("paper", "ink", "link")
PAIR = r":(?:light-dark\({0},{0}\)|var\(--lightningcss-light,{0}\)var\(--lightningcss-dark,{0}\))".format(r"#([0-9a-f]{3,6})")


def theme_colors(css) -> dict:
    """Read the colors of the light and the dark theme.

    The variables of ssss, such as ``--light-paper``, are used if they are there. The last value counts, as in a browser, so a
    theme of the site wins. Otherwise it is the first value of the variables of Blades, such as ``--pico-color``.

    Args:
        css: The stylesheets, joined in the order that pages link to them.

    Returns:
        The colors of the background, the text and the links, for ``light`` and ``dark``. They are written as browsers give
        them.

    Raises:
        ValueError: If a color is missing, or is written in another way than ``#1a2b3c`` or ``#abc``.
        IndexError: If the stylesheets have ``--light-paper``, but lack another of the variables of ssss.

    Example:
        >>> light = "--light-paper: #fff; --light-ink: #373c44; --light-link: #0172ad;"
        >>> theme_colors(light + "--dark-paper: #000; --dark-ink: #c2c7d0; --dark-link: #01aaff;")["light"]
        ('rgb(255, 255, 255)', 'rgb(55, 60, 68)', 'rgb(1, 114, 173)')
    """
    if "--light-" + VARIABLES[0] + ":" in css:
        return {theme: tuple(_last(css, "--" + theme + "-" + name) for name in VARIABLES) for theme in ("light", "dark")}
    pairs = [_pair(css, name) for name in PROPERTIES]
    return {"light": tuple(light for light, dark in pairs), "dark": tuple(dark for light, dark in pairs)}


def _last(css, name) -> str:
    """Read the last value of a variable.

    Args:
        css: The stylesheets.
        name: The variable, with its two hyphens.

    Returns:
        The color, as browsers give it.

    Raises:
        ValueError: If the value isn't a color like ``#1a2b3c`` or ``#abc``.
        IndexError: If there is no such variable.

    Example:
        >>> _last("--light-ink: #fff; --light-ink: #ABCDEF;", "--light-ink")
        'rgb(171, 205, 239)'
    """
    value = re.findall(re.escape(name) + r":\s*([^;}]*)", css)[-1].strip()
    digits = re.fullmatch(r"#([0-9a-f]{6}|[0-9a-f]{3})", value, re.IGNORECASE)
    if not digits:
        raise ValueError(name + " is " + value + ", not a color like #1a2b3c")
    return _rgb(digits.group(1))


def _pair(css, name):
    """Read a variable that has a light and a dark color in the same value.

    The colors are written with ``light-dark``, or as ``lower-css`` rewrites that.

    Args:
        css: The stylesheets, without spaces in the value.
        name: The variable, with its two hyphens.

    Returns:
        The light and the dark color, as browsers give them.

    Raises:
        ValueError: If there is no such variable.

    Example:
        >>> _pair("a{--pico-color:light-dark(#fff,#000)}", "--pico-color")
        ['rgb(255, 255, 255)', 'rgb(0, 0, 0)']
    """
    found = re.search(re.escape(name) + PAIR, css)
    if not found:
        raise ValueError("the stylesheet has no light and dark " + name)
    return [_rgb(value) for value in found.groups() if value]


def _rgb(value) -> str:
    """Write a color as browsers give it.

    Args:
        value: The three or six digits of the color, without ``#``.

    Returns:
        The color.

    Example:
        >>> _rgb("fff"), _rgb("13171f")
        ('rgb(255, 255, 255)', 'rgb(19, 23, 31)')
    """
    digits = value if len(value) == 6 else "".join(digit * 2 for digit in value)
    return "rgb(" + ", ".join(str(int(digits[i:i + 2], 16)) for i in (0, 2, 4)) + ")"
