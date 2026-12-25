# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

from ssss.generate.committed import Committed
from ssss.generate.dates import warn_about_unsaved_dates, write_dates
from ssss.generate.forgotten import warn_about_forgotten_updates
from ssss.generate.older_dates import moving_dates, save_moved_dates, with_new_dates
from ssss.generate.output import empty_output
from ssss.generate.special_files import SpecialFiles
from ssss.render import AutomaticDates, JinjaEngine, Site


def build(config):
    moving = moving_dates(config, config["automatic_dates"])
    committed = Committed(config["searchpath"], config["encoding"], config["rules"][0].is_satisfied_by)
    site = bake(config, committed, moving.changes)
    SpecialFiles(config.config, site.output.copies, site.meta_of_built).write()
    if config["read_only"]:
        warn_about_unsaved_dates(site.dates.new)
    else:
        save_moved_dates(config, with_new_dates(moving, site.dates.new))
        new = {name: dates for name, dates in site.dates.new.items() if name not in moving.entries}
        write_dates(config["searchpath"], config["encoding"], new)
    warn_about_forgotten_updates(config, committed, site, moving.entries)


def bake(config, committed, moving) -> Site:
    dates = AutomaticDates(config["automatic_dates"], committed.before_change, moving=moving)
    empty_output(config["outpath"], config["searchpath"])
    engine = JinjaEngine(
        config["searchpath"],
        encoding=config["encoding"],
        followlinks=config["followlinks"],
        variables=config["env_globals"],
    )
    site = Site(config, engine, dates)
    site.render()
    return site
