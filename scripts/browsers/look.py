# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

# Narrower windows, such as phones, are filled from side to side.
WIDE = 576

# Reads both themes, and what the page looks like when the system decides. Colors fade in, so that is turned off first.
SCRIPT = """
const root = document.documentElement, main = document.querySelector("main"), look = {};
const link = document.querySelector("main a:not([role=button])");
const style = (element, name) => getComputedStyle(element)[name];
const still = document.createElement("style");
still.textContent = "* { transition: none !important }";
document.head.append(still);
for (const theme of ["light", "dark"]) {
  root.dataset.theme = theme;
  look[theme] = [style(root, "backgroundColor"), style(root, "color"), link && style(link, "color")];
}
delete root.dataset.theme;
look.system = style(root, "backgroundColor");
look.padding = main && style(main, "paddingTop");
look.width = main && style(main, "maxWidth");
look.window = window.innerWidth;
look.content = root.scrollWidth;
look.heading = (document.querySelector("h1") || {innerText: ""}).innerText;
return look;
"""


def problems(look, colors, dark_system) -> list[str]:
    """What is wrong with a page, given how a browser shows it and the colors its stylesheet asks for."""
    found = ["the {} theme has the colors {}, not {}".format(theme, look[theme], colors[theme])
             for theme in ("light", "dark")
             if any(shown and shown != color for shown, color in zip(look[theme], colors[theme]))]
    expected = colors["dark" if dark_system else "light"][0]
    if look["system"] != expected:
        found.append("the background is {} when the system decides, not {}".format(look["system"], expected))
    if look["padding"] is None:
        found.append("the page has no main element")
    if look["padding"] in ("", "0px"):
        found.append("main has no space above it")
    if look["content"] > look["window"]:
        found.append("the page scrolls sideways")
    if look["window"] >= WIDE and look["width"] in ("", "none"):
        found.append("main has no largest width")
    if not look["heading"].strip():
        found.append("no heading is shown")
    return found
