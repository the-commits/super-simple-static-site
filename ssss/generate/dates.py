# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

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


def _write(path, encoding, dates):
    meta = read_meta(path, encoding)
    if any(meta.get(key.lower()) != change.before for key, change in dates.items()):
        raise ValueError("someone wrote another date during the build")
    before = path.read_bytes()
    text = before.decode(encoding)
    if text.encode(encoding) != before:
        raise UnicodeError("the page would not stay the same in " + encoding)
    for key, change in dates.items():
        text = with_front_matter(text, key, change.after)
    overwrite_file(path, text.encode(encoding))
