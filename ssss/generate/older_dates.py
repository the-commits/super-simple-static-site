# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import hashlib
import logging
from datetime import datetime
from itertools import starmap
from pathlib import Path

import yaml

from ssss.common.md import meta_of, parse_date, read_text, without_front_matter
from ssss.generate.dates import change_dates
from ssss.render import Change, JinjaEngine, is_automatic, is_on_a_later_day
from ssss.render.specification import Visible

logger = logging.getLogger(__name__)

KEYS = {"published": "Date", "updated": "Updated"}


def convert_dates(config):
    if not convert_older_dates(config, dict.fromkeys(KEYS, True)):
        logger.info("There is no %s to convert", config["older_dates_file"].name)


def moving_dates(config, chosen) -> tuple[dict, dict]:
    known = _read(config["older_dates_file"])
    names = JinjaEngine(config["searchpath"], config["encoding"], config["followlinks"]).names() if known else []
    older = OlderDates(known, chosen, names)
    changes = {name: older.taken_by(name, read_text(Path(config["searchpath"], name), config["encoding"]))
               for name in names if Visible().is_satisfied_by(name) and config["rules"][0].is_satisfied_by(name)}
    left = {name: entry for name, entry in older.left.items() if any(field in entry for field in KEYS)}
    return {name: dates for name, dates in changes.items() if dates}, left


def convert_older_dates(config, chosen) -> bool:
    file = config["older_dates_file"]
    if not file.exists():
        return False
    changes, left = moving_dates(config, chosen)
    change_dates(config["searchpath"], config["encoding"], changes)
    if changes:
        logger.info("Moved the dates of %s from %s to their front matter%s", _pages(changes), file.name,
                    ". Commit them" if left else ", and removed the file. Commit both changes together")
    elif not left:
        logger.info("Removed %s, because no page needs it. Commit the removal", file.name)
    _keep(file, left)
    return True


class OlderDates:
    def __init__(self, known, chosen, names, now=None):
        super().__init__()
        self.left = dict(known)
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
        dates = self.__dates_of(entry, mark, entry.get("published") if "published" in automatic else said["published"])
        return {KEYS[field]: Change(said[field], dates[field]) for field in automatic if dates.get(field)}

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


def _keep(file, left):
    if not left:
        file.unlink()
        return
    if left != _read(file):
        file.write_text(yaml.safe_dump(left, allow_unicode=True), encoding="utf-8")
    logger.info("%s still has the dates of %s. They are for pages that are gone, are drafts, or have automatic dates off. "
                "ssss --convert-dates moves those that are off too. Delete the file when you don't need the rest",
                file.name, _pages(left))


def _pages(names) -> str:
    return str(len(names)) + (" page" if len(names) == 1 else " pages")


def _mark(page) -> str:
    meta = meta_of(page)
    texts = str(meta.get("title") or ""), str(meta.get("description") or ""), without_front_matter(page).strip()
    return hashlib.sha256("\n".join(texts).encode("utf-8")).hexdigest()[:16]
