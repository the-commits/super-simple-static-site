# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import unittest

from ssss.configuration.arguments import read_arguments


class ReadArguments(unittest.TestCase):
    def test_nothing_is_chosen_without_arguments(self):
        chosen = vars(read_arguments([]))
        self.assertEqual({name for name, value in chosen.items() if value}, set())

    def test_customize_works_with_and_without_a_name(self):
        self.assertIsNone(read_arguments([]).customize)
        self.assertEqual(read_arguments(["--customize"]).customize, "")
        self.assertEqual(read_arguments(["--customize", "blog.j2"]).customize, "blog.j2")


if __name__ == "__main__":
    unittest.main()
