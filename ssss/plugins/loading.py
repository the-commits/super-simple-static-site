# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Load the plugins that a site has chosen, and collect what they offer."""

from copy import deepcopy

from ssss.plugins.finder import find_plugin, open_directory
from ssss.plugins.offers import Offered, Offers


def load_plugins(chosen, directory, serving) -> Offered:
    """Call every plugin that is to be used, in the order of the settings.

    Args:
        chosen: The ``Chosen`` plugins.
        directory: Where the plugins of the site are.
        serving: Whether the site is shown with ``--serve``. Otherwise those for ``dev`` aren't loaded.

    Returns:
        What the plugins offer. Empty if there are none, and then nothing is looked for.

    Raises:
        ValueError: If a plugin is missing, has a mistake, or offers something that it may not. The message says what to do.
    """
    offered = Offered()
    plugins = [(name, settings, False) for name, settings in chosen.production.items()]
    if serving:
        plugins += [(name, settings, True) for name, settings in chosen.dev.items()]
    if plugins:
        open_directory(directory)
    for name, settings, only_watches in plugins:
        function, origin = find_plugin(name, directory)
        offers = Offers(offered, origin, chosen, only_watches)
        origin.guard(function)(offers, deepcopy(settings))
        offers.close()
    return offered
