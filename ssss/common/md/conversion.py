# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""The Markdown library, prepared once and then used for every page."""

from functools import lru_cache

import markdown

PAGE_EXTENSIONS = ("meta", "fenced_code", "tables", "sane_lists")
PREPARED_AT_MOST = 16


def converter(*extensions) -> markdown.Markdown:
    r"""Give a converter that knows nothing of the page before.

    To prepare one takes about as long as to convert a short page, so the same is given each time. Use it at once, and not in
    two threads at the same time. It also works after a page that couldn't be converted.

    Args:
        *extensions: The names of the extensions to Markdown, such as ``tables``, or what ``page_extension`` gives.

    Returns:
        The converter. After ``convert``, its ``Meta`` has the front matter if ``meta`` is one of the extensions.

    Example:
        >>> converter("meta").convert("Title: Pets\n\n*Cats*")
        '<p><em>Cats</em></p>'
    """
    is_only_names = all(isinstance(extension, str) for extension in extensions)
    prepared = _prepared(*extensions) if is_only_names else _prepared_for_one_site(*extensions)
    prepared.parser.state.clear()
    return prepared.reset()


@lru_cache(maxsize=PREPARED_AT_MOST)
def _prepared(*extensions) -> markdown.Markdown:
    """Prepare a converter the first time that its extensions are asked for.

    Args:
        *extensions: The names of the extensions.

    Returns:
        The converter, as the last page left it.
    """
    return markdown.Markdown(extensions=extensions)


@lru_cache(maxsize=1)
def _prepared_for_one_site(*extensions) -> markdown.Markdown:
    """Prepare a converter with extensions that belong to a site.

    Only the last one is kept. The extensions know their site, so each one that is kept also keeps a whole site in memory.

    Args:
        *extensions: The extensions, and the names of others.

    Returns:
        The converter, as the last page left it.
    """
    return markdown.Markdown(extensions=extensions)


def page_extension(extension, settings) -> markdown.extensions.Extension:
    """Prepare one more extension for the pages, and see that it works together with those of ssss.

    Args:
        extension: Its name, such as ``toc``, or an extension that is already made.
        settings: Its settings by name, if it is given by name.

    Returns:
        The extension, to give to ``converter``. Python-Markdown raises its own errors if there is no such extension, or if it
        has no such setting.

    Example:
        >>> converter(page_extension("toc", {})).convert("# Tea")
        '<h1 id="tea">Tea</h1>'
    """
    made = markdown.Markdown().build_extension(extension, settings) if isinstance(extension, str) else extension
    markdown.Markdown(extensions=[*PAGE_EXTENSIONS, made]).convert("")
    return made
