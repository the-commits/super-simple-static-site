# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import re

PROPERTIES = ("--pico-background-color", "--pico-color", "--pico-primary")
VARIABLES = ("paper", "ink", "link")
PAIR = r":(?:light-dark\({0},{0}\)|var\(--lightningcss-light,{0}\)var\(--lightningcss-dark,{0}\))".format(r"#([0-9a-f]{3,6})")


def theme_colors(css) -> dict:
    """The background, text and link color a stylesheet gives each theme, written the way browsers report them."""
    if "--light-" + VARIABLES[0] + ":" in css:
        return {theme: tuple(_last(css, "--" + theme + "-" + name) for name in VARIABLES) for theme in ("light", "dark")}
    pairs = [_pair(css, name) for name in PROPERTIES]
    return {"light": tuple(light for light, dark in pairs), "dark": tuple(dark for light, dark in pairs)}


def _last(css, name) -> str:
    value = re.findall(re.escape(name) + r":\s*([^;}]*)", css)[-1].strip()
    digits = re.fullmatch(r"#([0-9a-f]{6}|[0-9a-f]{3})", value, re.IGNORECASE)
    if not digits:
        raise ValueError(name + " is " + value + ", not a color like #1a2b3c")
    return _rgb(digits.group(1))


def _pair(css, name):
    found = re.search(re.escape(name) + PAIR, css)
    if not found:
        raise ValueError("the stylesheet has no light and dark " + name)
    return [_rgb(value) for value in found.groups() if value]


def _rgb(value) -> str:
    digits = value if len(value) == 6 else "".join(digit * 2 for digit in value)
    return "rgb(" + ", ".join(str(int(digits[i:i + 2], 16)) for i in (0, 2, 4)) + ")"
