# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Find updates that nobody got a date for, because the change was committed before the site was built.

A build compares pages with the last commit. A change that is already committed can't be seen that way.
"""

import logging
from pathlib import Path

from ssss.common.md import meta_of, parse_date, parse_moment, read_text
from ssss.render import is_automatic, is_on_a_later_day, words_of

logger = logging.getLogger(__name__)


def warn_about_forgotten_updates(config, committed, site, moved):
    """Warn about pages that the last commit changed without a new ``Updated``, and tell which line to write.

    Nothing is written. Only the last commit is looked at, so the warning goes away with the next one.

    Args:
        config: The settings, with ``searchpath``, ``encoding`` and ``automatic_dates``.
        committed: The ``Committed`` for the source directory.
        site: The rendered ``Site``. Only what it publishes is looked at, and not pages that got a date in this build.
        moved: What the older file with dates says about the pages that took their dates from it. A page with ``updated`` there
            has a date, also if it can't be written in the page.

    Raises:
        OSError: If a page can't be read.
        UnicodeError: If a page has another encoding.
    """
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
    """Tell if a page should have got a new ``Updated`` when it was changed.

    Args:
        chosen: The setting ``dates``: True or False for ``published`` and ``updated``.
        name: The source file.
        before: Its text before the last commit.
        after: Its text now.
        moment: When the last commit was made. It must be a date.

    Returns:
        True if ssss takes care of ``Updated`` for the page, the title, description or text has changed, and ``Updated`` isn't
        a new date: it is as before, still ``yes``, or gone. The commit must also be from a later day than the dates that the
        page has.
    """
    meta = meta_of(after)
    said = meta.get("updated")
    return (is_automatic(chosen, "updated", name, None if parse_date(said) else said)
            and (parse_date(said) is None or said == meta_of(before).get("updated"))
            and is_on_a_later_day(moment, meta.get("date"))
            and is_on_a_later_day(moment, said)
            and words_of(before) != words_of(after))
