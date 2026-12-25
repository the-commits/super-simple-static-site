# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Judge how a page looks in a browser.

``SCRIPT`` is run in the page. It shows both themes, and then none, so that the system decides. What it gives back is the
``look`` that ``problems`` takes.
"""

NARROWEST_WINDOW_WITH_MARGINS = 576

SCRIPT = """
const root = document.documentElement, main = document.querySelector("main"), look = {};
const link = document.querySelector("main a:not([role=button])");
const style = (element, name) => getComputedStyle(element)[name];
const noFading = document.createElement("style");
noFading.textContent = "* { transition: none !important }";
document.head.append(noFading);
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
    """Tell what is wrong with the look of a page.

    Args:
        look: What ``SCRIPT`` found: the colors as ``light``, ``dark`` and ``system``, the ``padding`` above and the largest
            ``width`` of ``main``, the widths of the ``window`` and the ``content``, and the ``heading``. ``padding`` and
            ``width`` are ``None`` if there is no ``main``.
        colors: The colors that each theme should have, from ``theme_colors``.
        dark_system: Whether the browser says that the system is dark.

    Returns:
        One text for each problem. Empty if all is well. The color of links isn't checked on a page without links. A narrow
        window, such as that of a phone, needs no largest width.
    """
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
    if look["window"] >= NARROWEST_WINDOW_WITH_MARGINS and look["width"] in ("", "none"):
        found.append("main has no largest width")
    if not look["heading"].strip():
        found.append("no heading is shown")
    return found
