# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Read the part of ``ssss.yml`` that says which plugins to use."""

from difflib import get_close_matches
from typing import NamedTuple

SWITCHES = ("hooks", "events")
CATEGORIES = ("production", "dev")


class Chosen(NamedTuple):
    """What a site has chosen under ``plugins``.

    Attributes:
        hooks: Whether plugins may change the steps of a build.
        events: Whether plugins may listen to them.
        production: The settings of each plugin that is used in every build, by its name.
        dev: The same for those that are only used with ``--serve``, and may only listen.
    """

    hooks: bool = False
    events: bool = False
    production: dict = {}
    dev: dict = {}


def chosen_plugins(said) -> Chosen:
    """Check what ``ssss.yml`` says about plugins.

    Args:
        said: The value of ``plugins``. ``None`` if it is blank or missing.

    Returns:
        The choices. What is left out is off.

    Raises:
        ValueError: If something can't be used. The message says what to write.

    Example:
        >>> chosen_plugins({"hooks": True, "production": {"gallery": {"columns": 3}, "smile": None}}).production
        {'gallery': {'columns': 3}, 'smile': {}}
    """
    said = _names_and_values(said, "plugins")
    for name in said:
        if name not in (*SWITCHES, *CATEGORIES):
            raise ValueError("plugins: " + str(name) + " isn't known. " + _hint(str(name)))
    switches = {name: _yes_or_no(said.get(name), name) for name in SWITCHES}
    plugins = {category: _names_and_values(said.get(category), category) for category in CATEGORIES}
    for name in plugins["production"]:
        if name in plugins["dev"]:
            raise ValueError("plugins: " + str(name) + " is in both production and dev. Choose one of them")
    return Chosen(**switches, **{category: {_usable(name): _names_and_values(settings, name)
                                            for name, settings in chosen.items()} for category, chosen in plugins.items()})


def _names_and_values(said, name) -> dict:
    """Refuse something else than names and values.

    Args:
        said: What is written.
        name: What to call it in the message.

    Returns:
        The names and values. Empty if nothing is written.

    Raises:
        ValueError: If it is something else, such as a list.
    """
    if said is not None and not isinstance(said, dict):
        raise ValueError(str(name) + " must hold names and values, such as gallery: with its settings below, not " + str(said))
    return said or {}


def _yes_or_no(said, name) -> bool:
    """Refuse something else than yes and no.

    Args:
        said: What is written. ``None`` counts as no.
        name: The name of the switch.

    Returns:
        True for yes.

    Raises:
        ValueError: If it is something else, such as ``"yes"`` in quotes.
    """
    if not isinstance(said, bool | None):
        raise ValueError("plugins: " + name + " must be yes or no, without quotes, not " + str(said))
    return bool(said)


def _usable(name) -> str:
    """Refuse a name that no plugin can have.

    Args:
        name: What is written.

    Returns:
        The name.

    Raises:
        ValueError: If it isn't a name in Python, since it is also that of a file with Python code.
    """
    if isinstance(name, str) and name.isidentifier() and not name.startswith("_"):
        return name
    suggestion = str(name).replace("-", "_")
    raise ValueError("plugins: " + str(name) + " can't be the name of a plugin. "
                     + ("Write " + suggestion if suggestion.isidentifier() else "Use letters, digits and _"))


def _hint(name) -> str:
    """Say what may have been meant by an unknown name.

    Args:
        name: The name.

    Returns:
        A sentence with the most likely name, or with where plugins are written.
    """
    nearest = get_close_matches(name.lower(), (*SWITCHES, *CATEGORIES), n=1)
    return "Did you mean " + nearest[0] + "?" if nearest else "Write it under production or dev if it is a plugin"
