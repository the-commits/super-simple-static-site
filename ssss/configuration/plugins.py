# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Join what the plugins offer with the settings of a build. The nearest name wins: the page, ``ssss.yml``, plugins, ssss."""

import logging
import os
from copy import deepcopy
from functools import partial

from ssss.common.fs.directory import holds
from ssss.common.application.variables import application_default_site
from ssss.plugins import mistake_in_markdown
from ssss.render import ALWAYS_FROM_SSSS, FUNCTIONS_OF_SSSS, filter_names, names_in_shared_templates

logger = logging.getLogger(__name__)


def with_variables(defaults, settings, offered) -> dict:
    """Put the variables of plugins among the default settings, so that what ``ssss.yml`` says wins over them.

    Args:
        defaults: The default settings, with ``site``.
        settings: All settings, with their default values.
        offered: What the plugins offer, as ``Offered``.

    Returns:
        The default settings, with the variables under ``site``.

    Raises:
        ValueError: If a plugin has a mistake, or wants to replace ``site`` itself.
    """
    site = dict(defaults["site"])
    for origin, variables in offered.variables:
        given = variables(deepcopy(settings["site"]))
        _refuse_names_of_ssss(given, origin)
        site |= given
    return defaults | {"site": site}


def with_plugins(config, offered, directory) -> dict:
    """Add what the plugins offer to the settings of a build, and warn if a name is taken from ssss or from another plugin.

    Args:
        config: The settings, see ``build_config``.
        offered: What the plugins offer, as ``Offered``.
        directory: The full path of the directory with the plugins of the site.

    Returns:
        The settings. ``env_globals`` has the functions too, and there are more names:

        - ``functions``, ``filters``: The functions and the filters, by name.
        - ``markdown``: The extensions to Markdown.
        - ``markdown_mistake``: A function that takes an error from one of them, and gives one that names the plugin.
        - ``more_files``: Pairs of an ``Origin``, and a function that takes the pages and gives more files.
        - ``lent``: Where the site puts what plugins can use when the pages are made.

    Raises:
        ValueError: If a name can't be taken, or if the output would be emptied where the plugins are.
    """
    if holds(config["outpath"], directory):
        raise ValueError("output " + config["outpath"] + " is emptied before every build, but holds the plugins. "
                         "Give it a directory of its own.")
    _tell_about_names(config, offered)
    return config | {
        "env_globals": offered.functions | config["env_globals"], "functions": offered.functions, "filters": offered.filters,
        "markdown": tuple(extension for _, extension in offered.markdown),
        "markdown_mistake": partial(mistake_in_markdown, [origin for origin, _ in offered.markdown]),
        "more_files": offered.files, "lent": offered.lent,
        "not_sources": (*config["not_sources"], directory)}


def directory_of_plugins(settings_file) -> str:
    """Tell where the plugins of a site are.

    Args:
        settings_file: The path of the file with the settings.

    Returns:
        The full path of ``plugins`` beside it. It may not exist.
    """
    return os.path.join(os.path.dirname(os.path.abspath(settings_file)), "plugins")


def _tell_about_names(config, offered):
    """Warn about each function and filter that takes the name of another, or that nobody can use.

    Args:
        config: The settings of the build.
        offered: What the plugins offer.

    Raises:
        ValueError: If a function has a name that always comes from ssss.
    """
    for text in offered.replaced:
        logger.warning("%s", text)
    for (kind, name), origin in offered.origins.items():
        if kind == "functions":
            _refuse_names_of_ssss([name], origin)
            _refuse_names_of_values(name, origin)
        if kind == "functions" and name in config["env_globals"]:
            logger.warning("%s: %s isn't used, since the settings have that name", origin, name)
        elif name in (FUNCTIONS_OF_SSSS if kind == "functions" else filter_names()):
            logger.warning("%s: %s replaces the one in ssss", origin, name)


def _refuse_names_of_ssss(names, origin):
    """Refuse names that every layout must be able to count on.

    Args:
        names: The names that a plugin wants to use.
        origin: The ``Origin`` of the plugin.

    Raises:
        ValueError: If one of them can't be taken.
    """
    for name in names:
        if name in ALWAYS_FROM_SSSS:
            raise ValueError(str(origin) + ": " + name + " always comes from ssss. Choose another name")


def _refuse_names_of_values(name, origin):
    """Refuse a function with the name of a value. Every page would get the function where a template asks for the value.

    Args:
        name: The name of the function.
        origin: The ``Origin`` of the plugin.

    Raises:
        ValueError: If the name is one of those.
    """
    if name in (names_in_shared_templates() | {*application_default_site()}) - {*FUNCTIONS_OF_SSSS}:
        raise ValueError(str(origin) + ": ssss uses the name " + name + " for something else. Choose another name")
