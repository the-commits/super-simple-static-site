# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import json
import unittest

from ssss.common.steps import CHANGED, WATCHED, Steps


class Clock:
    def __init__(self):
        self.now = 0

    def __call__(self):
        return self.now

    def takes(self, seconds, value=None):
        self.now += seconds
        return value


class Hooks(unittest.TestCase):
    def test_a_step_without_hooks_gives_what_is_made(self):
        made = {"title": "Tea"}
        self.assertIs(Steps().run("meta", "tea.md", lambda: made), made)

    def test_hooks_change_the_value_in_their_order(self):
        steps = Steps(hooks=[("html", lambda html, page: html + "1"), ("html", lambda html, page: html + page),
                             ("markdown", lambda text, page: "other")])
        self.assertEqual(steps.run("html", "tea.md", lambda: "Tea"), "Tea1tea.md")

    def test_a_hook_gets_a_copy(self):
        def rename(meta, page):
            meta["topics"].append("Drinks")
            return meta

        kept = {"topics": ["Tea"]}
        changed = Steps(hooks=[("meta", rename)]).run("meta", "tea.md", lambda: kept)
        self.assertEqual((kept, changed), ({"topics": ["Tea"]}, {"topics": ["Tea", "Drinks"]}))

    def test_a_hook_must_give_the_same_kind_of_value(self):
        steps = Steps(hooks=[("html", lambda html, page: None)])
        with self.assertRaisesRegex(ValueError, "^a hook for html gave NoneType instead of str. Let it return the value$"):
            steps.run("html", "tea.md", lambda: "Tea")

    def test_only_some_steps_can_be_changed(self):
        for step in (*WATCHED, "tea"):
            with self.assertRaisesRegex(ValueError, "^" + step + " can't be changed. Choose one of settings, read, meta"):
                Steps(hooks=[(step, lambda value, page: value)])


class Events(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.told = []

    def steps(self, *steps, **more):
        return Steps(listeners=[(step, self.told.append) for step in steps], clock=self.clock, **more)

    def test_a_step_is_told_when_it_is_done(self):
        self.assertEqual(self.steps("html").run("html", "tea.md", lambda: self.clock.takes(2, "Tea")), "Tea")
        self.assertEqual([event[:3] for event in self.told], [("html", "tea.md", 2)])

    def test_only_the_steps_that_are_asked_for_are_told(self):
        steps = self.steps("feed")
        for step in ("feed", "sitemap"):
            steps.run(step, "", lambda: None)
        self.assertEqual([event.step for event in self.told], ["feed"])

    def test_a_star_is_every_step(self):
        steps = self.steps("*")
        for step in (*CHANGED, *WATCHED):
            steps.run(step, "", lambda: "")
        self.assertEqual([event.step for event in self.told], [*CHANGED, *WATCHED])

    def test_an_unknown_step_is_refused(self):
        with self.assertRaisesRegex(ValueError, "^tea isn't a step. Choose \\* or one of settings, "):
            self.steps("tea")

    def test_time_in_other_steps_is_not_counted(self):
        steps = self.steps("build", "read")

        def read(page):
            return steps.run("read", page, lambda: self.clock.takes(100, ""))

        def build():
            self.clock.takes(1)
            for page in ("a.md", "b.md"):
                steps.run("meta", page, lambda: self.clock.takes(10, read(page)))
            self.clock.takes(1)

        steps.run("build", "", build)
        self.assertEqual([event[:3] for event in self.told],
                         [("read", "a.md", 100), ("read", "b.md", 100), ("build", "", 2)])

    def test_time_in_hooks_belongs_to_the_step(self):
        steps = self.steps("html", hooks=[("html", lambda html, page: self.clock.takes(5, html))])
        steps.run("html", "tea.md", lambda: self.clock.takes(1, "Tea"))
        self.assertEqual(self.told[0].seconds, 6)

    def test_time_in_a_listener_belongs_to_no_step(self):
        steps = Steps(listeners=[("html", lambda event: self.clock.takes(50)), ("build", self.told.append)], clock=self.clock)
        steps.run("build", "", lambda: steps.run("html", "tea.md", lambda: self.clock.takes(1, "Tea")))
        self.assertEqual(self.told[0].seconds, 0)

    def test_a_step_that_fails_is_not_told_but_its_time_is_not_blamed_on_others(self):
        steps = self.steps("*")

        def build():
            with self.assertRaises(KeyError):
                steps.run("html", "tea.md", lambda: {}[self.clock.takes(3)])

        steps.run("build", "", build)
        self.assertEqual([event[:3] for event in self.told], [("build", "", 0)])

    def test_an_event_can_be_sent_as_json(self):
        self.steps("html").run("html", "tea.md", lambda: self.clock.takes(0.5, "Tea"))
        self.assertEqual(json.loads(json.dumps(self.told[0]._asdict())),
                         {"step": "html", "page": "tea.md", "seconds": 0.5, "message": ""})

    def test_something_that_happens_can_be_told_with_a_message(self):
        steps = Steps(listeners=[("warning", self.told.append), ("warning", lambda event: self.clock.takes(9)),
                                 ("build", self.told.append)], clock=self.clock)
        steps.run("build", "", lambda: steps.tell("warning", message="Look"))
        self.assertEqual([tuple(event) for event in self.told], [("warning", "", 0, "Look"), ("build", "", 0, "")])
        Steps().tell("warning", message="Nobody hears")


if __name__ == "__main__":
    unittest.main()
