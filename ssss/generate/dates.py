# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import codecs
import logging
from pathlib import Path

from ssss.common.fs.file import overwrite_file
from ssss.common.md import read_meta, with_front_matter

logger = logging.getLogger(__name__)


def write_dates(searchpath, encoding, new):
    for name, dates in new.items():
        keys = " and ".join(dates)
        try:
            _write(Path(searchpath, name), encoding, dates)
            logger.info("Wrote %s in %s. Commit it with the page", keys, name)
        except (OSError, ValueError) as e:
            logger.warning("%s is not saved in %s, and becomes new again in the next build: %s", keys, name, e)


def warn_about_unsaved_dates(new):
    for name in (name for name, dates in new.items() if "Date" in dates):
        logger.warning("%s has no Date of its own, and is new in every build. "
                       "Build it without --read-only, and commit it", name)


def change_dates(searchpath, encoding, changes):
    failed = []
    for name, dates in _each_page_once(searchpath, changes).items():
        try:
            _write(Path(searchpath, name), encoding, dates)
        except (OSError, ValueError) as e:
            lines = ", ".join(key + ": " + change.after for key, change in dates.items())
            failed.append(name + ": " + str(e) + ". Write this in its front matter yourself: " + lines)
    if failed:
        raise ValueError("\n".join(failed))


def _each_page_once(searchpath, changes) -> dict:
    names = {}
    for name in changes:
        page = Path(searchpath, name).stat()
        names.setdefault((page.st_dev, page.st_ino), name)
    return {name: changes[name] for name in names.values()}


def _write(path, encoding, dates):
    meta = read_meta(path, encoding)
    unsaved = {key: change for key, change in dates.items() if meta.get(key.lower()) != change.after}
    if any(meta.get(key.lower()) != change.before for key, change in unsaved.items()):
        raise ValueError("someone wrote another date during the build")
    if unsaved:
        _write_lines(path, encoding, unsaved)


def _write_lines(path, encoding, dates):
    before = path.read_bytes()
    encoding = _without_a_mark_of_its_own(encoding) if not before.startswith(codecs.BOM_UTF8) else encoding
    text = before.decode(encoding)
    if text.encode(encoding) != before:
        raise UnicodeError("the page would not stay the same in " + encoding)
    for key, change in dates.items():
        text = with_front_matter(text, key, change.after)
    overwrite_file(path, text.encode(encoding))


def _without_a_mark_of_its_own(encoding) -> str:
    return "utf-8" if codecs.lookup(encoding).name == "utf-8-sig" else encoding
