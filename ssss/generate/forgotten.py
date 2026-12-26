# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import logging
from pathlib import Path

from ssss.common.md import meta_of, parse_date, parse_moment, read_text, yes_or_no
from ssss.render import is_automatic, is_on_a_later_day, words_of

logger = logging.getLogger(__name__)


def warn_about_forgotten_updates(config, committed, site, moved):
    last_commit = committed.last_moment()
    has_a_date_now = {*site.dates.new, *(name for name, entry in moved.items() if "updated" in entry)}
    for name, before in committed.before_last_commit().items() if parse_moment(last_commit) else ():
        if name in site.sources.values() and name not in has_a_date_now:
            after = read_text(Path(config["searchpath"], name), config["encoding"])
            if _is_forgotten(config["automatic_dates"], name, before, after, last_commit):
                logger.warning("%s was changed in the last commit without a new Updated. "
                               "To get one, write this in its front matter, in place of any older one:\nUpdated: %s", name,
                               parse_moment(last_commit).isoformat(" ", "minutes"))


def _is_forgotten(chosen, name, before, after, moment) -> bool:
    meta = meta_of(after)
    said = meta.get("updated")
    return (is_automatic(chosen, "updated", name, None if parse_date(said) else said)
            and (said == meta_of(before).get("updated") or yes_or_no(said) is True)
            and is_on_a_later_day(moment, meta.get("date"))
            and is_on_a_later_day(moment, said)
            and words_of(before) != words_of(after))
