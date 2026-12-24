# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

from ssss.generate.output import empty_output
from ssss.generate.special_files import SpecialFiles
from ssss.render import JinjaEngine, Site


def build(config):
    site = bake(config)
    SpecialFiles(config.config, site.copies, site.meta_of_built, site.generated_pages).write()


def bake(config):
    empty_output(config["outpath"])
    engine = JinjaEngine(
        config["searchpath"],
        encoding=config["encoding"],
        followlinks=config["followlinks"],
        filters=config["filters"],
        variables=config["env_globals"],
    )
    site = Site(config, engine)
    site.render()
    return site
