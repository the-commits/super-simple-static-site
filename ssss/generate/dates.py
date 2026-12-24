# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import logging
import os
from itertools import starmap
from pathlib import Path

import yaml

from ssss.common.md import parse_date

logger = logging.getLogger(__name__)

ABOUT_THE_FILE = "# ssss keeps the dates of the pages here. Commit this file together with the pages.\n"


def read_dates(file) -> dict:
    if not os.path.exists(file):
        return {}
    with open(file, "r", encoding="utf-8") as text:
        try:
            dates = yaml.safe_load(text) or {}
        except (yaml.YAMLError, ValueError) as e:
            raise ValueError(str(file) + ": " + str(e)) from e
    if not isinstance(dates, dict) or not all(starmap(_is_usable, dates.items())):
        raise ValueError(str(file) + " is where ssss keeps the dates of the pages, but it holds something else.")
    return {name: {field: str(value) for field, value in entry.items()} for name, entry in dates.items()}


def keep_dates(file, dates):
    if dates == read_dates(file):
        return
    text = (ABOUT_THE_FILE + yaml.safe_dump(dates, allow_unicode=True)).encode("utf-8")
    try:
        _replace(Path(os.path.realpath(file)), text)
        logger.info("Wrote dates to %s. Commit it together with the pages", os.path.basename(file))
    except OSError as e:
        logger.warning("The dates in %s are not saved, and become new again in the next build: %s", os.path.basename(file), e)


def _is_usable(name, entry) -> bool:
    return isinstance(name, str) and isinstance(entry, dict) and "text" in entry and all(
        parse_date(str(entry[field])) for field in ("published", "updated") if field in entry)


def _replace(file, text):
    unfinished = file.with_name("." + file.name + ".new")
    try:
        unfinished.write_bytes(text)
        os.replace(unfinished, file)
    finally:
        unfinished.unlink(missing_ok=True)
