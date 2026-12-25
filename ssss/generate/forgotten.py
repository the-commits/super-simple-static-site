# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import logging
from pathlib import Path

from ssss.common.md import meta_of, parse_date, parse_moment, read_text
from ssss.render import is_automatic, is_on_a_later_day, words_of

logger = logging.getLogger(__name__)


def warn_about_forgotten_updates(config, committed, site):
    last_commit = committed.last_moment()
    for name, before in committed.before_last_commit().items():
        if site.is_page(name) and name in site.sources.values() and name not in site.dates.new:
            after = read_text(Path(config["searchpath"], name), config["encoding"])
            if _is_forgotten(config["automatic_dates"], name, before, after, last_commit):
                logger.warning("%s was changed in the last commit without a new Updated. "
                               "To get one, write this in its front matter:\nUpdated: %s", name,
                               parse_moment(last_commit).isoformat(" ", "minutes"))


def _is_forgotten(chosen, name, before, after, moment) -> bool:
    meta = meta_of(after)
    said = meta.get("updated")
    return (is_automatic(chosen, "updated", name, None if parse_date(said) else said)
            and said == meta_of(before).get("updated")
            and is_on_a_later_day(moment, meta.get("date"))
            and words_of(before) != words_of(after))
