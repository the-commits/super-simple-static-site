# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""A build from start to finish."""

from ssss.common.io import warnings_told_in
from ssss.common.steps import Steps
from ssss.generate.committed import Committed
from ssss.generate.dates import (
    warn_about_unreadable_dates,
    warn_about_unsaved_dates,
    warn_about_what_is_not_committed,
    write_dates,
)
from ssss.generate.forgotten import warn_about_forgotten_updates
from ssss.generate.more_files import write_more_files
from ssss.generate.older_dates import moving_dates, save_moved_dates, with_new_dates
from ssss.generate.output import empty_output
from ssss.generate.special_files import SpecialFiles
from ssss.render import AutomaticDates, JinjaEngine, Site
from ssss.render.cache import read_again


def build(config) -> str:
    """Build the whole site: the pages, the special files, and the dates that are new. All of it is the step ``build``.

    Args:
        config: The settings, from ``Application``. With ``read_only``, nothing in the source is changed.

    Returns:
        With ``strict``, why nobody can say if an ``Updated`` is forgotten. Empty if that is checked, or if no page shall have
        such a date.

    Raises:
        ValueError: If the output holds files that ssss didn't build, or if something in the source has an error.
        OSError: If a file can't be read or written, or a template is missing.
    """
    steps = config.config.get("steps") or Steps()
    try:
        with warnings_told_in(steps):
            return steps.run("build", "", lambda: _build(config))
    finally:
        steps.forget_warnings()


def _build(config) -> str:
    """Do what ``build`` does, in the right order.

    The older file with dates is read before the output is emptied, so that a mistake in it doesn't cost the last build. Dates
    are written in the source when everything else is done, so a build that fails changes no page.

    Args:
        config: The settings, from ``Application``.

    Returns:
        The same as ``build``.
    """
    moving = moving_dates(config, config["automatic_dates"])
    committed = Committed(config["searchpath"], config["encoding"], config["rules"][0].is_satisfied_by)
    site = bake(config.config, committed, moving.changes)
    if config["read_only"]:
        warn_about_unsaved_dates(site.dates.new)
    else:
        site.steps.run("dates", "", lambda: _save_dates(config, moving, site.dates.new))
    warn_about_unreadable_dates(site)
    warn_about_forgotten_updates(config, committed, site, moving.entries)
    if not config["strict"]:
        return ""
    warn_about_what_is_not_committed(site.dates.new, moving.changes, config["older_dates_file"])
    return committed.why_unknown(site.dates.followed)


def _save_dates(config, moving, new):
    """Write the new dates in the pages, or in the older file for those that it still has.

    Args:
        config: The settings, from ``Application``.
        moving: What ``moving_dates`` gave.
        new: The new dates, as in ``AutomaticDates.new``.

    Raises:
        OSError: If a page can't be read or written.
    """
    save_moved_dates(config, with_new_dates(moving, new))
    outside_the_older_file = {name: dates for name, dates in new.items() if name not in moving.entries}
    write_dates(config["searchpath"], config["encoding"], outside_the_older_file)


def bake(config, committed, moving, now=None) -> Site:
    """Empty the output, render the pages, and write the special files and those of plugins. Nothing is written in the source.

    Args:
        config: The settings, see ``build_config``.
        committed: The ``Committed`` for the source directory, which shows if a page has changed.
        moving: Dates from the older file that aren't written in the pages yet, a ``Change`` by ``Date`` or ``Updated`` for
            each source file. The pages are rendered as if they were.
        now: The moment that new dates get, with a time zone. The current one if it is left out.

    Returns:
        The rendered ``Site``. It knows which dates are new.

    Raises:
        ValueError: If the output holds files that ssss didn't build, or if something in the source has an error.
        OSError: If a file can't be read or written, or a template is missing.
    """
    empty_output(config["outpath"], config["searchpath"])
    site = open_site(config, committed, moving, now)
    site.render()
    special_files = SpecialFiles(config, site.output.copies, site.meta_of_built)
    special_files.write()
    if config.get("more_files"):
        site.steps.run("files", "", lambda: write_more_files(config["more_files"], special_files.pages, site.output))
    return site


def open_site(config, committed, moving, now=None, remember=read_again) -> Site:
    """Prepare a site. No page is read or written yet.

    Args:
        config: The settings, see ``build_config``.
        committed: The ``Committed`` for the source directory.
        moving: Dates from the older file, as in ``bake``.
        now: The moment that new dates get, as in ``bake``.
        remember: A function that is used as ``FileCache.of_file``.

    Returns:
        The ``Site``.
    """
    engine = JinjaEngine(
        config["searchpath"],
        encoding=config["encoding"],
        followlinks=config["followlinks"],
        variables=config["env_globals"],
        filters=config.get("filters"),
    )
    dates = AutomaticDates(config["automatic_dates"], committed.before_change, now, moving)
    return Site(config, engine, dates, remember)
