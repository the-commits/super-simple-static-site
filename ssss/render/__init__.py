# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Turn the source files of a site into pages.

Most of what the rest of ssss needs of the rendering is collected here. ``Site`` renders a whole site. It asks each file which
``Rule`` it follows, a ``Route`` where it is published, and an ``Engine`` for its template.
"""

from .contract import Engine, Route, Rule, Specification, Value
from .dates import AutomaticDates
from .dates import Change
from .dates import is_automatic
from .dates import is_on_a_later_day
from .dates import words_of
from .engine import JinjaEngine, filter_names, names_in_shared_templates
from .listing import posts
from .page import find_template
from .route import BlogRoute
from .rule import ALWAYS_FROM_SSSS, FUNCTIONS_OF_SSSS, CopyRule, MarkdownRule, PlainRule
from .site import Site
from .specification import Binary, Matching, Visible
from .value import CleanPageUrl, MarkdownName, MarkdownUrl, Name, OutputName, PageUrl, Url
