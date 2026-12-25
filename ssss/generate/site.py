# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

from ssss.generate.committed import Committed
from ssss.generate.dates import warn_about_unsaved_dates, write_dates
from ssss.generate.older_dates import moving_dates, save_moved_dates
from ssss.generate.output import empty_output
from ssss.generate.special_files import SpecialFiles
from ssss.render import AutomaticDates, JinjaEngine, Site


def build(config):
    moving = moving_dates(config, config["automatic_dates"])
    site = bake(config, moving.changes)
    SpecialFiles(config.config, site.copies, site.meta_of_built).write()
    if config["read_only"]:
        warn_about_unsaved_dates(site.dates.new)
    else:
        failed, _ = save_moved_dates(config, moving)
        new = {name: dates for name, dates in site.dates.new.items() if name not in failed}
        write_dates(config["searchpath"], config["encoding"], new)


def bake(config, moving) -> Site:
    committed = Committed(config["searchpath"], config["encoding"])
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
