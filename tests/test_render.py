# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import unittest
from pathlib import Path

from ssss.render.contract import Engine, Rule, Specification, Value
from ssss.render.value import Name, OutputName, PageUrl, Url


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


class Values(unittest.TestCase):
    def test_name_is_a_posix_path(self):
        self.assertEqual(Name(Path("blog") / "post.md").value(), "blog/post.md")
        self.assertEqual(Name("blog/post.md"), Name(Path("blog/post.md")))

    def test_output_name_has_the_output_extension(self):
        self.assertEqual(OutputName("blog/post.md").value(), "blog/post.html")
        self.assertEqual(OutputName("v1.2.md").value(), "v1.2.html")

    def test_url_is_the_rooted_output_name(self):
        self.assertEqual(Url("blog/post.md").value(), "/blog/post.html")
        self.assertEqual(Url("index.md").value(), "/index.html")

    def test_page_url_has_no_extension_and_no_index(self):
        self.assertEqual(PageUrl("blog/post.md").value(), "/blog/post")
        self.assertEqual(PageUrl("blog/index.md").value(), "/blog")
        self.assertEqual(PageUrl("index.md").value(), "/")
        self.assertEqual(PageUrl("reindex.md").value(), "/reindex")


if __name__ == "__main__":
    unittest.main()
