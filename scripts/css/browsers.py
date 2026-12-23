# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>


def read_browsers(text) -> list[str]:
    """The browsers in a browserslist file: one per line, without comments and empty lines."""
    browsers = [line.split("#")[0].strip() for line in text.splitlines()]
    if not any(browsers):
        raise ValueError("the browsers file names no browsers")
    return [browser for browser in browsers if browser]
