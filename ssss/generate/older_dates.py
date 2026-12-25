# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Move the dates that ssss 3.7.0 kept in a file, usually ``ssss.dates.yml``, to the front matter of the pages.

For each page the file has ``published``, ``updated``, or both, and ``text``, a fingerprint of what the page said when it was
last built. The fingerprint shows if a page has changed since then, and finds a page that has got a new name. When no page
needs the file any more, it is removed.
"""

import hashlib
import logging
from datetime import datetime
from itertools import starmap
from pathlib import Path
from typing import NamedTuple

import yaml

from ssss.common.fs.file import overwrite_file
from ssss.common.md import meta_of, parse_date, read_text, without_front_matter
from ssss.generate.dates import change_dates
from ssss.render import Change, JinjaEngine, is_automatic, is_on_a_later_day
from ssss.render.specification import Visible

logger = logging.getLogger(__name__)

NAMED_AT_MOST = 5
KEYS = {"published": "Date", "updated": "Updated"}


class Moving(NamedTuple):
    """What the older file with dates means for the pages of a site. Nothing is written yet.

    Attributes:
        changes: The dates that go to the pages: a ``Change`` by ``Date`` or ``Updated`` for each source file that gets any.
        entries: What the file shall say about each page that took something from it, if its dates can't be written in the
            page.
        left: What stays in the file whatever happens, by source file: dates of pages that are gone or are drafts, and dates
            that aren't automatic. What has no date at all isn't kept.
    """

    changes: dict
    entries: dict
    left: dict


def convert_dates(config):
    """Move the dates from the older file to the pages, without building the site. It is what ``--convert-dates`` does.

    Dates are moved also if the site has automatic dates off. Some stay in the file, and that is no error: those of
    pages that are gone or are drafts, and of pages outside the blog that don't ask for dates. Without the file, nothing
    happens.

    Args:
        config: The settings, from ``Application``.

    Raises:
        ValueError: If a date couldn't be moved, or the file couldn't be changed. All other dates are moved anyway. Also if the
            file holds something else than dates, or a page has another encoding.
        OSError: If the file or a page can't be read.
    """
    file = config["older_dates_file"]
    if not file.exists():
        logger.info("There is no %s to convert", file.name)
        return
    failed, is_saved = save_moved_dates(config, moving_dates(config, dict.fromkeys(KEYS, True)))
    if failed or not is_saved:
        raise ValueError("Not every date could be moved from " + file.name)


def moving_dates(config, chosen) -> Moving:
    """Decide which dates in the older file go to which page. Nothing is written.

    Args:
        config: The settings, with ``older_dates_file``, ``searchpath``, ``encoding``, ``followlinks``, ``rules`` and
            ``automatic_dates``.
        chosen: Which dates to move to posts that don't ask for them: True or False for ``published`` and ``updated``.

    Returns:
        The ``Moving``. It is empty if there is no such file, and then no page is read.

    Raises:
        ValueError: If the file holds something else than dates, or a page has another encoding.
        OSError: If the file or a page can't be read.
    """
    known = _read(config["older_dates_file"])
    names = JinjaEngine(config["searchpath"], config["encoding"], config["followlinks"]).names() if known else []
    older = OlderDates(known, chosen, names, config["older_dates_file"].name, config["automatic_dates"])
    changes = {name: older.taken_by(name, read_text(Path(config["searchpath"], name), config["encoding"]))
               for name in names if Visible().is_satisfied_by(name) and config["rules"][0].is_satisfied_by(name)}
    left = {name: entry for name, entry in older.left.items() if any(field in entry for field in KEYS)}
    return Moving({name: dates for name, dates in changes.items() if dates}, older.entries, left)


def with_new_dates(moving, new) -> Moving:
    """Add the dates that the build has given to pages that also take dates from the older file.

    If the page can't be written, the new date is saved in the file instead, so that the next build doesn't make another one.

    Args:
        moving: The ``Moving``.
        new: The new dates for each source file, as in ``AutomaticDates.new``. Pages that take nothing from the file are
            ignored.

    Returns:
        A new ``Moving``. Where both have a date, the new one is used.
    """
    changes = {name: moving.changes.get(name, {}) | new.get(name, {}) for name in moving.entries}
    entries = {name: entry | {field: new[name][key].after for field, key in KEYS.items() if key in new.get(name, {})}
               for name, entry in moving.entries.items()}
    return moving._replace(changes={name: dates for name, dates in changes.items() if dates}, entries=entries)


def save_moved_dates(config, moving) -> tuple[dict, bool]:
    """Write the dates in the pages, and take them away from the older file.

    What can't be done is told as a warning, and doesn't stop the build. A date is never taken from the file if its page
    couldn't be written.

    Args:
        config: The settings, with ``older_dates_file``, ``searchpath`` and ``encoding``.
        moving: The ``Moving``.

    Returns:
        The error for each source file that couldn't be written, and whether the file is as it should be. It is, if there is no
        file.
    """
    file = config["older_dates_file"]
    if not file.exists():
        return {}, True
    failed = change_dates(config["searchpath"], config["encoding"], moving.changes)
    _tell(file.name, moving.changes, failed)
    is_saved = _save(file, moving.left, {name: moving.entries[name] for name in failed})
    if moving.changes or not is_saved:
        logger.info("On a server that builds what you have committed, use --read-only")
    return failed, is_saved


def _tell(file, changes, failed):
    """Tell how many pages got their dates, and what to write by hand in those that didn't.

    Args:
        file: The name of the older file.
        changes: The dates that were to be written, for each source file.
        failed: The error for each source file that couldn't be written.
    """
    for name, reason in failed.items():
        lines = "".join("\n" + key + ": " + change.after for key, change in changes[name].items())
        logger.warning("%s keeps its dates in %s: %s. Write this first in the page, or second if its first line is ---:%s",
                       name, file, reason, lines)
    moved = len(changes) - len(failed)
    if moved:
        logger.info("Moved the dates of %s from %s to their front matter. Commit them", _pages(moved), file)


class OlderDates:
    """Gives the dates in the older file to the pages, one page at a time.

    A page that takes an entry removes it from ``left``, so that two pages never get the same dates.

    Attributes:
        left: What the file says about pages that haven't taken it. Dates that a page can't take yet stay here, under the name
            that the page has now.
        entries: For each page that took an entry, what the file shall say if the dates can't be written in the page.
    """

    def __init__(self, known, chosen, names, file, chosen_by_site):
        """Start with all dates in the file.

        Args:
            known: What the file says, by source file. It isn't changed.
            chosen: Which dates to move to posts that don't ask for them: True or False for ``published`` and ``updated``.
            names: Every file in the source, also drafts. An entry for one of them isn't given to a page with another name.
            file: The name of the older file, for warnings.
            chosen_by_site: The setting ``dates``. It decides whether a page also gets new dates, which ``chosen`` doesn't.
        """
        super().__init__()
        self.left = dict(known)
        self.entries = {}
        self.__chosen = chosen
        self.__chosen_by_site = chosen_by_site
        self.__names = set(names)
        self.__file = file
        self.__now = datetime.now().astimezone().isoformat(" ", "minutes")

    def taken_by(self, name, page) -> dict:
        """Give a page its dates from the file.

        Args:
            name: The source file.
            page: Its text.

        Returns:
            A ``Change`` by ``Date`` or ``Updated``. Empty if the page gets no date from the file. A date that the page says
            itself wins. If the file says something else, a warning tells it, and the date in the file is dropped.
        """
        meta, mark = meta_of(page), _mark(page)
        said = {field: meta.get(key.lower()) for field, key in KEYS.items()}
        automatic = [field for field in KEYS if is_automatic(self.__chosen, field, name, said[field])]
        source = name if name in self.left else self.__moved_from(mark, parse_date(said["published"])) if automatic else None
        if source is None:
            return {}
        entry = self.left.pop(source)
        kept = {field: entry[field] for field in KEYS if field in entry and field not in automatic and not said[field]}
        if kept:
            self.left[name] = kept | {"text": entry["text"]}
        self.__warn_about_other_dates(name, entry, {field: said[field] for field in KEYS if field not in automatic})
        published = entry.get("published") if "published" in automatic else said["published"]
        dates = {"published": published, "updated": self.__updated(name, entry, mark, published, said)}
        moving = {field: dates[field] for field in automatic if dates[field]}
        self.entries[name] = kept | moving | {"text": mark if "updated" in automatic else entry["text"]}
        return {KEYS[field]: Change(said[field], date) for field, date in moving.items()}

    def __moved_from(self, mark, has_a_date) -> str | None:
        """Find the name that a page had before, by looking for one with the same text that is gone.

        Args:
            mark: The fingerprint of the page.
            has_a_date: The date that the page says, or ``None``. A page with a date doesn't take an entry with a date of
                publishing, so that it doesn't get what belongs to another page.

        Returns:
            The older name, or ``None``.
        """
        return next((name for name, entry in self.left.items() if entry["text"] == mark and name not in self.__names
                     and not (has_a_date and "published" in entry)), None)

    def __warn_about_other_dates(self, name, entry, said):
        """Warn if a page and the file have different dates.

        Args:
            name: The source file.
            entry: What the file says about it.
            said: What the page says for the dates that aren't automatic, by ``published`` and ``updated``. ``None`` if it says
                nothing.
        """
        for field, written in said.items():
            if written and field in entry and written != entry[field]:
                logger.warning("%s says %s: %s, and %s %s. The page decides",
                               name, KEYS[field], written, self.__file, entry[field])

    def __updated(self, name, entry, mark, published, said) -> str | None:
        """Decide when a page was last updated.

        Args:
            name: The source file.
            entry: What the file says about it.
            mark: The fingerprint of the page now.
            published: The date of publishing, from the page or the file. ``None`` if there is none.
            said: What the page says, by ``published`` and ``updated``.

        Returns:
            Now, if the site has automatic updates and the page has changed since the fingerprint was made, on a later day than
            the publishing. Otherwise the date in the file. ``None`` if there is none, or if that isn't on a later day than the
            publishing either.
        """
        first = published or (self.__now if self.__is_filled_in("published", name, said) else None)
        is_changed = entry["text"] != mark and self.__is_filled_in("updated", name, said)
        updated = self.__now if is_changed and is_on_a_later_day(self.__now, first) else entry.get("updated")
        return updated if updated and is_on_a_later_day(updated, first) else None

    def __is_filled_in(self, field, name, said) -> bool:
        """Tell if a build of this site gives a page a new date.

        Args:
            field: ``published`` or ``updated``.
            name: The source file.
            said: What the page says, by ``published`` and ``updated``.

        Returns:
            What ``is_automatic`` says, with the choices of the site.
        """
        return is_automatic(self.__chosen_by_site, field, name, said[field])


def _read(file) -> dict:
    """Read the older file.

    Args:
        file: The file, as a ``Path``.

    Returns:
        What it says about each source file, with all values as text. Empty if there is no file, or nothing in it.

    Raises:
        ValueError: If it isn't YAML, or holds something else than dates. Without this, it could be a file of someone else,
            which would be changed or removed.
        OSError: If it can't be read.
    """
    if not file.exists():
        return {}
    try:
        dates = yaml.safe_load(file.read_text(encoding="utf-8")) or {}
    except (yaml.YAMLError, ValueError) as e:
        raise ValueError(str(file) + ": " + str(e)) from e
    if not isinstance(dates, dict) or not all(starmap(_is_usable, dates.items())):
        raise ValueError(str(file) + " is where ssss 3.7.0 kept the dates of the pages, but it holds something else.")
    return {name: {field: str(value) for field, value in entry.items()} for name, entry in dates.items()}


def _is_usable(name, entry) -> bool:
    """Tell if a part of the older file is about a page.

    Args:
        name: The key, which should be a source file.
        entry: The value, which can be anything that YAML has.

    Returns:
        True if it has a fingerprint, and if the dates that it has can be read.

    Example:
        >>> _is_usable("blog/a.md", {"published": "2026-01-02", "text": "5f1c"}), _is_usable("blog/a.md", {"text": "5f1c"})
        (True, True)
        >>> _is_usable("blog/a.md", {"published": "soon", "text": "5f1c"}), _is_usable("title", "Tea")
        (False, False)
    """
    return isinstance(name, str) and isinstance(entry, dict) and "text" in entry and all(
        parse_date(str(entry[field])) for field in KEYS if field in entry)


def _save(file, left, kept) -> bool:
    """Write what is left in the older file, and tell what it is.

    Args:
        file: The file, as a ``Path``.
        left: What no page has taken.
        kept: What was taken by pages that couldn't be written. It wins over ``left``. The person already has a warning about
            these, so the rest isn't mentioned until they are done.

    Returns:
        False if the file couldn't be changed or removed. A warning tells why.
    """
    try:
        _write(file, left | kept)
    except OSError as e:
        logger.warning("%s can't be changed: %s", file.name, e)
        return False
    if left and not kept:
        names = ": " + ", ".join(left) if len(left) <= NAMED_AT_MOST else ""
        logger.info("%s still has the dates of %s%s. They are for pages that are gone, are drafts, or have automatic dates "
                    "off. ssss --convert-dates moves those that are off too. Delete the file when you don't need the rest",
                    file.name, _pages(len(left)), names)
    return True


def _write(file, dates):
    """Write the older file, or remove it if there is nothing to say in it.

    Args:
        file: The file, as a ``Path``. It must exist.
        dates: What it shall say about each source file. If it says that already, it isn't touched. Otherwise its comments are
            lost.

    Raises:
        OSError: If it can't be written or removed.
    """
    if not dates:
        file.unlink()
        logger.info("Removed %s, because no page needs it. Commit the removal", file.name)
    elif dates != _read(file):
        overwrite_file(file, yaml.safe_dump(dates, allow_unicode=True).encode("utf-8"))


def _pages(number) -> str:
    """Write a number of pages.

    Args:
        number: How many they are.

    Returns:
        The number and the right form of the word.

    Example:
        >>> _pages(1), _pages(2)
        ('1 page', '2 pages')
    """
    return str(number) + (" page" if number == 1 else " pages")


def _mark(page) -> str:
    r"""Make the fingerprint of a page, in the same way as ssss 3.7.0.

    If it was made in another way, every page in the file would look changed, and get a new ``Updated``.

    Args:
        page: The text of the page.

    Returns:
        16 letters and digits, made from the title, the description and the text. Dates and other lines in the front matter
        don't count.

    Example:
        >>> _mark("# Two\n\nText\n"), _mark("Date: 2026-01-02\n\n# Two\n\nText\n")
        ('490e16579205c524', '490e16579205c524')
    """
    meta = meta_of(page)
    texts = str(meta.get("title") or ""), str(meta.get("description") or ""), without_front_matter(page).strip()
    return hashlib.sha256("\n".join(texts).encode("utf-8")).hexdigest()[:16]
