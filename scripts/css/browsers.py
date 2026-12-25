# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Read which browsers a stylesheet must work in."""


def read_browsers(text) -> list[str]:
    r"""Read a browserslist file.

    Args:
        text: The text of the file, with one browser on each line. What follows ``#`` is a comment.

    Returns:
        The browsers, such as ``Firefox 115``, in the order of the file.

    Raises:
        ValueError: If there are none. The stylesheet would not be rewritten for anyone.

    Example:
        >>> read_browsers("# The oldest ones\nFirefox 115\n\nSafari 15.6 # a phone\n")
        ['Firefox 115', 'Safari 15.6']
    """
    browsers = [line.split("#")[0].strip() for line in text.splitlines()]
    if not any(browsers):
        raise ValueError("the browsers file names no browsers")
    return [browser for browser in browsers if browser]
