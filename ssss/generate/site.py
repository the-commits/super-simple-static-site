# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

from ssss.generate.committed import Committed
from ssss.generate.dates import warn_about_unsaved_dates, write_dates
from ssss.generate.older_dates import convert_older_dates, moving_dates
from ssss.generate.output import empty_output
from ssss.generate.special_files import SpecialFiles
from ssss.render import AutomaticDates, JinjaEngine, Site


def build(config):
    if not config["read_only"]:
        convert_older_dates(config, config["automatic_dates"])
    site = bake(config)
    SpecialFiles(config.config, site.copies, site.meta_of_built).write()
    if config["read_only"]:
        warn_about_unsaved_dates(site.dates.new)
    else:
        write_dates(config["searchpath"], config["encoding"], site.dates.new)


def bake(config) -> Site:
    chosen = config["automatic_dates"]
    committed = Committed(config["searchpath"], config["encoding"])
    moving, _ = moving_dates(config, chosen)
    dates = AutomaticDates(chosen, committed.before_change, moving=moving)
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
