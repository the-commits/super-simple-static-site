# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

from ssss.generate.committed import Committed
from ssss.generate.dates import write_dates
from ssss.generate.output import empty_output
from ssss.generate.special_files import SpecialFiles
from ssss.render import AutomaticDates, JinjaEngine, Site


def build(config):
    site = bake(config)
    SpecialFiles(config.config, site.copies, site.meta_of_built).write()
    write_dates(config["searchpath"], config["encoding"], site.dates.new)


def bake(config) -> Site:
    dates = AutomaticDates(config["automatic_dates"], Committed(config["searchpath"], config["encoding"]).before_change)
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
