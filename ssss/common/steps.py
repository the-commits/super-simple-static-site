# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""The steps of a build, where others can change a value or be told that something is done."""

import time
from collections import defaultdict
from copy import deepcopy
from typing import NamedTuple

CHANGED = ("settings", "read", "meta", "markdown", "html", "layout", "write")
WATCHED = ("build", "posts", "topics", "breadcrumbs", "copy", "resize", "sitemap", "feed", "llms", "robots", "agent_files",
           "files", "dates", "warning", "change", "show", "reload")
EVERY_STEP = "*"


class Event(NamedTuple):
    """Tells that a step is done. It holds only plain data, so that it can be sent to another program.

    Attributes:
        step: The name of the step.
        page: The source file that the step was for. Empty if it was for the whole site.
        seconds: How long the step took, without the steps inside it. 0 for something that only happens, such as a warning.
        message: What there is to say about it: the text of a warning, or ``styles`` or ``reload`` for what a browser is told.
            Empty for most steps.
    """

    step: str
    page: str
    seconds: float
    message: str = ""


class Steps:
    """Runs the steps of a build, with the hooks that change their values and the listeners that are told about them.

    A hook gets a copy of the value and the name of the page, and returns the value to use instead. A listener gets an
    ``Event`` when the step is done, and can't change anything.
    """

    def __init__(self, hooks=(), listeners=(), clock=time.perf_counter):
        """Prepare the steps. Without hooks and listeners they cost almost nothing.

        Args:
            hooks: Pairs of a step in ``CHANGED`` and a function that takes the value and the page. Those for the same step are
                called in their order, each with what the one before it returned.
            listeners: Pairs of a step, or ``*`` for every step, and a function that takes an ``Event``.
            clock: A function that gives the time in seconds.

        Raises:
            ValueError: If there is no such step, or if a hook is for a step that can only be watched.
        """
        self.__hooks = _by_step(hooks, CHANGED, " can't be changed. Choose one of ")
        self.__listeners = _by_step(listeners, (EVERY_STEP, *CHANGED, *WATCHED), " isn't a step. Choose ")
        self.__clock = clock
        self.__seconds_inside = 0
        self.__warnings = set()

    def with_more(self, hooks, listeners) -> "Steps":
        """Add hooks and listeners, which are called after those that are here already.

        Args:
            hooks: Pairs of a step and a function, as when ``Steps`` is made.
            listeners: The same for those who listen.

        Returns:
            New steps. The same ones if there is nothing to add.
        """
        if not hooks and not listeners:
            return self
        return Steps([*_pairs(self.__hooks), *hooks], [*_pairs(self.__listeners), *listeners], self.__clock)

    def changes(self, *steps) -> bool:
        """Tell if there is a hook for any of some steps.

        Args:
            *steps: The names of the steps.

        Returns:
            True if the value of at least one of them can be changed.

        Example:
            >>> steps = Steps(hooks=[("html", lambda html, page: html)])
            >>> steps.changes("read", "html"), steps.changes("read")
            (True, False)
        """
        return any(step in self.__hooks for step in steps)

    def is_heard(self, step) -> bool:
        """Tell if somebody listens for a step.

        Args:
            step: The name of the step.

        Returns:
            True if there is a listener for it, or for every step.

        Example:
            >>> steps = Steps(listeners=[("warning", print)])
            >>> steps.is_heard("warning"), steps.is_heard("build")
            (True, False)
        """
        return step in self.__listeners or EVERY_STEP in self.__listeners

    def run(self, step, page, make) -> object:
        """Run a step.

        Args:
            step: Its name, one of ``CHANGED`` or ``WATCHED``.
            page: The source file that it is for. Empty if it is for the whole site.
            make: A function without arguments that does the work, and returns the value of the step.

        Returns:
            The value, as the hooks want it.

        Raises:
            ValueError: If a hook returns another kind of value. Errors in the work, in a hook or in a listener come as they
                are, and then nobody is told that the step is done.

        Example:
            >>> steps = Steps(hooks=[("markdown", lambda text, page: text.replace(":)", "\N{SLIGHTLY SMILING FACE}"))])
            >>> steps.run("markdown", "tea.md", lambda: "Tea :)") == "Tea \N{SLIGHTLY SMILING FACE}"
            True
        """
        if not self.__listeners:
            return self.__changed(step, page, make())
        started, before = self.__clock(), self.__seconds_inside
        self.__seconds_inside = 0
        try:
            value = self.__changed(step, page, make())
            self.__call_listeners(Event(step, page, self.__clock() - started - self.__seconds_inside))
            return value
        finally:
            self.__seconds_inside = before + self.__clock() - started

    def tell(self, step, page="", message=""):
        """Tell those who listen about something that happens, without any work to measure.

        Args:
            step: Its name, one of ``WATCHED``.
            page: The file that it is about. Empty if it is about the whole site.
            message: What to say about it.
        """
        started = self.__clock()
        self.__call_listeners(Event(step, page, 0, message))
        self.__seconds_inside += self.__clock() - started

    def warn(self, text):
        """Tell those who listen about a warning, unless they have been told since the last ``forget_warnings``.

        Args:
            text: The warning.
        """
        if text not in self.__warnings:
            self.__warnings.add(text)
            self.tell("warning", message=text)

    def forget_warnings(self):
        """Tell every warning again, since the site is built again or something has changed."""
        self.__warnings.clear()

    def __changed(self, step, page, value):
        """Let the hooks of a step change its value.

        Args:
            step: The name of the step.
            page: The source file.
            value: What the step has made.

        Returns:
            The value that the last hook returned, or the same value if there are no hooks.

        Raises:
            ValueError: If a hook returns another kind of value.
        """
        for hook in self.__hooks.get(step, ()):
            changed = hook(deepcopy(value), page)
            if not isinstance(changed, type(value)):
                raise ValueError("a hook for " + step + " gave " + type(changed).__name__ + " instead of "
                                 + type(value).__name__ + ". Let it return the value")
            value = changed
        return value

    def __call_listeners(self, event):
        """Give an event to those who listen for its step, and then to those who listen for every step.

        Args:
            event: The ``Event``.
        """
        for listener in (*self.__listeners.get(event.step, ()), *self.__listeners.get(EVERY_STEP, ())):
            listener(event)


def _pairs(functions) -> list[tuple]:
    """Write functions that are sorted by step as pairs again.

    Args:
        functions: A list of functions for each step.

    Returns:
        Pairs of a step and a function.
    """
    return [(step, function) for step, those in functions.items() for function in those]


def _by_step(pairs, allowed, refusal) -> dict:
    """Sort functions by the step they are for.

    Args:
        pairs: Pairs of a step and a function.
        allowed: The steps to choose from.
        refusal: What to say between the wrong name and the ones that are allowed.

    Returns:
        A list of functions for each step, in the order they were given.

    Raises:
        ValueError: If a step isn't allowed.
    """
    functions = defaultdict(list)
    for step, function in pairs:
        if step not in allowed:
            raise ValueError(step + refusal + ", ".join(allowed).replace("*, ", "* or one of "))
        functions[step].append(function)
    return dict(functions)
