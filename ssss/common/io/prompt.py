# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Questions to the person who runs ssss."""


def confirm_overwrite(path) -> bool:
    """Ask if a file that exists may be overwritten.

    Args:
        path: The path of the file, as text. It is shown in the question.

    Returns:
        True only if the answer is ``y`` or ``Y``. No answer is a no, also when nobody can answer, such as in a script.
    """
    try:
        answer = input(path + " already exists. Overwrite? [y/N] ")
        return answer.strip().lower() == "y"
    except EOFError:
        return False
