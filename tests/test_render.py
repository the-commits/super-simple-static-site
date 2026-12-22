# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import unittest

from ssss.render.contract import Engine, Rule, Specification, Value


class Held(Value):
    def __init__(self, held):
        super().__init__()
        self.__held = held

    def value(self):
        return self.__held


class OtherHeld(Held):
    pass


class Contract(unittest.TestCase):
    def test_interfaces_must_be_implemented_by_subclass(self):
        calls = (
            lambda: Value().value(),
            lambda: Specification().is_satisfied_by("index.md"),
            lambda: Rule().is_satisfied_by("index.md"),
            lambda: Rule().render(None, None),
            lambda: Engine().names(),
            lambda: Engine().get("index.md"),
            lambda: Engine().parse("text"),
        )
        for call in calls:
            with self.assertRaises(NotImplementedError):
                call()

    def test_rule_is_a_specification(self):
        self.assertIsInstance(Rule(), Specification)

    def test_values_are_equal_by_type_and_what_they_hold(self):
        self.assertEqual(Held("a"), Held("a"))
        self.assertEqual(len({Held("a"), Held("a"), Held("b")}), 2)
        self.assertNotEqual(Held("a"), Held("b"))
        self.assertNotEqual(Held("a"), OtherHeld("a"))
        self.assertNotEqual(Held("a"), "a")

    def test_value_as_text(self):
        self.assertEqual(str(Held("a")), "a")


if __name__ == "__main__":
    unittest.main()
