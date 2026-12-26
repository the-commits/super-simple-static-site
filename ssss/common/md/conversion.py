# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""The Markdown library, prepared once and then used for every page."""

from functools import lru_cache

import markdown


def converter(*extensions) -> markdown.Markdown:
    r"""Give a converter that knows nothing of the page before.

    To prepare one takes about as long as to convert a short page, so the same is given each time. Use it at once, and not in
    two threads at the same time.

    Args:
        *extensions: The names of the extensions to Markdown, such as ``tables``.

    Returns:
        The converter. After ``convert``, its ``Meta`` has the front matter if ``meta`` is one of the extensions.

    Example:
        >>> converter("meta").convert("Title: Pets\n\n*Cats*")
        '<p><em>Cats</em></p>'
    """
    return _prepared(*extensions).reset()


@lru_cache(maxsize=None)
def _prepared(*extensions) -> markdown.Markdown:
    """Prepare a converter the first time that its extensions are asked for.

    Args:
        *extensions: The names of the extensions.

    Returns:
        The converter, as the last page left it.
    """
    return markdown.Markdown(extensions=extensions)
