# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Plugins: Python code of others that adds to a site, or changes how it is built.

A plugin is a function called ``plugin``. It is called with an ``Offers`` and its own settings, and says there what it has. It
runs with the same rights as ssss. This package finds the plugins that ``ssss.yml`` names and collects what they offer. It
knows nothing of pages and templates: what the plugins offer reaches those through the settings of the build.
"""

from .chosen import Chosen, chosen_plugins
from .loading import load_plugins
from .mistakes import mistake_in_markdown
from .offers import Offered

__all__ = ["Chosen", "Offered", "chosen_plugins", "load_plugins", "mistake_in_markdown"]
