# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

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

KEYS = {"published": "Date", "updated": "Updated"}


class Moving(NamedTuple):
    changes: dict
    entries: dict
    left: dict


def convert_dates(config):
    file = config["older_dates_file"]
    if not file.exists():
        logger.info("There is no %s to convert", file.name)
        return
    failed, is_saved = save_moved_dates(config, moving_dates(config, dict.fromkeys(KEYS, True)))
    if failed or not is_saved:
        raise ValueError("Not every date could be moved from " + file.name)


def moving_dates(config, chosen) -> Moving:
    known = _read(config["older_dates_file"])
    names = JinjaEngine(config["searchpath"], config["encoding"], config["followlinks"]).names() if known else []
    older = OlderDates(known, chosen, names, config["older_dates_file"].name)
    changes = {name: older.taken_by(name, read_text(Path(config["searchpath"], name), config["encoding"]))
               for name in names if Visible().is_satisfied_by(name) and config["rules"][0].is_satisfied_by(name)}
    left = {name: entry for name, entry in older.left.items() if any(field in entry for field in KEYS)}
    return Moving({name: dates for name, dates in changes.items() if dates}, older.entries, left)


def save_moved_dates(config, moving) -> tuple[dict, bool]:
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
    for name, reason in failed.items():
        lines = "".join("\n" + key + ": " + change.after for key, change in changes[name].items())
        logger.warning("%s keeps its dates in %s: %s. Write this first in the page yourself:%s", name, file, reason, lines)
    moved = len(changes) - len(failed)
    if moved:
        logger.info("Moved the dates of %s from %s to their front matter. Commit them", _pages(moved), file)


class OlderDates:
    def __init__(self, known, chosen, names, called, now=None):
        super().__init__()
        self.left = dict(known)
        self.entries = {}
        self.__called = called
        self.__chosen = chosen
        self.__names = set(names)
        self.__now = (now or datetime.now().astimezone()).isoformat(" ", "minutes")

    def taken_by(self, name, page) -> dict:
        meta, mark = meta_of(page), _mark(page)
        said = {field: meta.get(key.lower()) for field, key in KEYS.items()}
        automatic = [field for field in KEYS if is_automatic(self.__chosen, field, name, said[field])]
        source = name if name in self.left else self.__moved_from(mark) if automatic else None
        if source is None:
            return {}
        entry = self.left[source]
        if all(field in automatic or said[field] for field in KEYS if field in entry):
            del self.left[source]
            self.__warn_about_other_dates(name, entry, said)
        dates = self.__dates_of(entry, mark, entry.get("published") if "published" in automatic else said["published"])
        moving = {field: dates[field] for field in automatic if dates.get(field)}
        self.entries[name] = entry | moving | {"text": mark}
        return {KEYS[field]: Change(said[field], date) for field, date in moving.items()}

    def __warn_about_other_dates(self, name, entry, said):
        for field, key in KEYS.items():
            if field in entry and parse_date(said[field]) and said[field] != entry[field]:
                logger.warning("%s says %s: %s, and %s %s. The page decides",
                               name, key, said[field], self.__called, entry[field])

    def __moved_from(self, mark) -> str | None:
        return next((name for name, entry in self.left.items() if entry["text"] == mark and name not in self.__names), None)

    def __dates_of(self, entry, mark, published) -> dict:
        is_changed = entry["text"] != mark and is_on_a_later_day(self.__now, published)
        updated = self.__now if is_changed else entry.get("updated")
        return {"published": published, "updated": updated if updated and is_on_a_later_day(updated, published) else None}


def _read(file) -> dict:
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
    return isinstance(name, str) and isinstance(entry, dict) and "text" in entry and all(
        parse_date(str(entry[field])) for field in KEYS if field in entry)


def _save(file, left, kept) -> bool:
    try:
        _write(file, left | kept)
    except OSError as e:
        logger.warning("%s can't be changed: %s", file.name, e)
        return False
    if left and not kept:
        logger.info("%s still has the dates of %s. They are for pages that are gone, are drafts, or have automatic dates off. "
                    "ssss --convert-dates moves those that are off too. Delete the file when you don't need the rest",
                    file.name, _pages(len(left)))
    return True


def _write(file, dates):
    if not dates:
        file.unlink()
        logger.info("Removed %s, because no page needs it. Commit the removal", file.name)
    elif dates != _read(file):
        overwrite_file(file, yaml.safe_dump(dates, allow_unicode=True).encode("utf-8"))


def _pages(number) -> str:
    return str(number) + (" page" if number == 1 else " pages")


def _mark(page) -> str:
    meta = meta_of(page)
    texts = str(meta.get("title") or ""), str(meta.get("description") or ""), without_front_matter(page).strip()
    return hashlib.sha256("\n".join(texts).encode("utf-8")).hexdigest()[:16]
