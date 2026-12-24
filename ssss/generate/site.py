# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

from ssss.generate.dates import keep_dates, read_dates
from ssss.generate.output import emptied_output
from ssss.generate.special_files import SpecialFiles
from ssss.render import AutomaticDates, JinjaEngine, Site


def build(config):
    dates = AutomaticDates(read_dates(config["dates_file"]), config["automatic_dates"], config["searchpath"])
    with emptied_output(config["outpath"], config["searchpath"]):
        site = bake(config, dates)
        SpecialFiles(config.config, site.copies, site.meta_of_built).write()
    keep_dates(config["dates_file"], site.dates.kept())


def bake(config, dates) -> Site:
    engine = JinjaEngine(
        config["searchpath"],
        encoding=config["encoding"],
        followlinks=config["followlinks"],
        variables=config["env_globals"],
    )
    site = Site(config, engine, dates)
    site.render()
    return site
