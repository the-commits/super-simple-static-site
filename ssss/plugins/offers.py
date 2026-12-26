# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""What a plugin can offer. ``Offers`` is the ``add`` that every plugin gets."""

import functools
from copy import deepcopy
from pathlib import Path

from ssss.common.md import page_extension
from ssss.common.steps import CHANGED, EVERY_STEP, WATCHED
from ssss.plugins.files import checked_files
from ssss.plugins.mistakes import mistake_in_markdown

STEPS_AFTER_THE_LISTS = ("layout", "write")
WHEN_TOLD = "when a step is told"


class Offered:
    """All that the plugins of a site offer.

    Attributes:
        functions: Functions for templates and pages, by name.
        filters: Filters for templates and pages, by name.
        variables: Functions that take the settings under ``site`` and give more of them.
        hooks: Pairs of a step and a function that changes its value.
        listeners: Pairs of a step and a function that is told when it is done.
        markdown: Pairs of an ``Origin`` and an extension to Markdown.
        files: Functions that take the pages and give more files.
        origins: Which plugin a function or filter comes from: its ``Origin``, by the kind and the name.
        replaced: What to warn about: texts that say which plugin has taken a name from another.
        lent: What the site lends to the plugins when its pages are made: ``posts``, ``all_topics`` and ``source``.
        inside: What the plugins are doing now where lists can't be asked for, such as ``in a hook for html``.
    """

    def __init__(self):
        """Start with nothing."""
        self.functions, self.filters, self.origins, self.lent = {}, {}, {}, {}
        self.variables, self.hooks, self.listeners, self.markdown, self.files, self.replaced = [], [], [], [], [], []
        self.inside = []

    def in_markdown(self, convert):
        """Convert a page with the extensions to Markdown. They can't ask for lists, since those may need the same converter.

        Args:
            convert: A function without arguments that does it.

        Returns:
            What the function gives.

        Raises:
            ValueError: If one of the extensions has a mistake.
        """
        self.inside.append("in an extension to Markdown")
        try:
            return convert()
        except (Exception, SystemExit) as e:
            raise mistake_in_markdown([origin for origin, _ in self.markdown], e) from e
        finally:
            self.inside.pop()


class Offers:
    """Takes what one plugin offers.

    The methods that take a function can be written above it, as in ``@add.function``. They give the function back unchanged.
    """

    def __init__(self, offered, origin, chosen, only_watches):
        """Prepare for one plugin.

        Args:
            offered: The ``Offered`` to add to.
            origin: The ``Origin`` of the plugin.
            chosen: The ``Chosen`` settings, which say if hooks and events are on.
            only_watches: Whether the plugin is for ``dev``, and may only listen to events.
        """
        self.__offered = offered
        self.__origin = origin
        self.__chosen = chosen
        self.__only_watches = only_watches
        self.__is_open = True

    def close(self):
        """Take nothing more, since the plugin has said what it has. What came later would never be used."""
        self.__is_open = False

    def variables(self, function):
        """Add variables to the site.

        Args:
            function: It takes a copy of the settings under ``site``, and returns more names and values for them. What
                ``ssss.yml`` says wins.

        Returns:
            The function.
        """
        self.__refuse_dev("variables")
        guarded = self.__guarded(function)

        def checked(site):
            """Call the function, and refuse what isn't names and values.

            Args:
                site: The settings under ``site``.

            Returns:
                The names and values.

            Raises:
                ValueError: If they can't be used.
            """
            given = guarded(site)
            if not isinstance(given, dict):
                raise ValueError(str(self.__origin) + ": variables must return names and values, not " + str(given))
            return given
        self.__offered.variables.append((self.__origin, checked))
        return function

    def function(self, function):
        """Add a function that pages and templates can call, under its own name.

        Args:
            function: The function. What it returns is written in the page as it is.

        Returns:
            The function.
        """
        return self.__named("functions", function)

    def filter(self, function):
        """Add a filter for pages and templates, under its own name.

        Args:
            function: It takes what is before the ``|``, and returns what to write instead.

        Returns:
            The function.
        """
        return self.__named("filters", function)

    def hook(self, step):
        """Change the value of a step in the build. ``hooks: yes`` must be in the settings.

        Args:
            step: The name of the step.

        Returns:
            What takes the function. That gets a copy of the value and the name of the page, and returns the value to use.

        Raises:
            ValueError: If hooks are off, or if the step can't be changed.
        """
        self.__refuse_dev("a hook")
        return self.__for_step(step, "hook", self.__chosen.hooks, CHANGED, self.__offered.hooks)

    def event(self, step):
        """Listen to a step in the build. ``events: yes`` must be in the settings.

        Args:
            step: The name of the step, or ``*`` for all of them.

        Returns:
            What takes the function. That gets an ``Event``, with ``step``, ``page``, ``seconds`` and ``message``.

        Raises:
            ValueError: If events are off, or if there is no such step.
        """
        allowed = (EVERY_STEP, *CHANGED, *WATCHED)
        return self.__for_step(step, "event", self.__chosen.events, allowed, self.__offered.listeners)

    def markdown(self, extension, **settings):
        """Add an extension to Markdown.

        Args:
            extension: Its name, such as ``toc``, or an ``Extension`` from Python-Markdown.
            **settings: The settings of the extension, if it is given by name.

        Raises:
            Exception: If there is no such extension or setting, as Python-Markdown raises it.
        """
        self.__refuse_late()
        self.__refuse_dev("an extension to Markdown")
        self.__offered.markdown.append((self.__origin, page_extension(extension, settings)))

    def files(self, function):
        """Add files to the built site. They are written last, and a file that is there already is kept.

        Args:
            function: It takes a list of all pages, each a dict as in ``sitemap.xml.j2``, and returns the content of each new
                file by its path in the site. A text is written in the encoding of the site, and bytes as they are.

        Returns:
            The function.
        """
        self.__refuse_dev("files")
        guarded = self.__guarded(function)
        self.__offered.files.append((self.__origin, lambda pages: checked_files(guarded(pages), self.__origin)))
        return function

    def posts(self, directory) -> list[dict]:
        """List the posts in a directory, as ``posts`` does in a page. It can only be used when the pages are made.

        Args:
            directory: The directory, counted from the source, such as ``blog``.

        Returns:
            The posts, newest first.
        """
        return self.__list("posts")(directory)

    def all_topics(self) -> list[dict]:
        """List the topics of the blog, as ``all_topics`` does in a page. It can only be used when the pages are made.

        Returns:
            The topics.
        """
        return deepcopy(self.__list("all_topics")())

    @property
    def source(self) -> Path:
        """Tell where the source of the site is. It can only be used when the pages are made.

        Returns:
            The full path.
        """
        return Path(self.__lent("source"))

    def __list(self, name):
        """Find a list that the site has lent to the plugins, unless it is being made at this moment.

        A post without a title is converted for the lists, to find its heading. A hook that asks for the list then would start
        it all over again, and never come to an end.

        Args:
            name: The name of the list.

        Returns:
            The function that gives it.

        Raises:
            ValueError: If it can't be used now.
        """
        if self.__offered.inside:
            raise ValueError("add." + name + " can't be used " + self.__offered.inside[-1] + ", since the lists may not be "
                             "ready. Use it in a function, in files, or in a hook for " + " or ".join(STEPS_AFTER_THE_LISTS))
        return self.__lent(name)

    def __lent(self, name):
        """Find what the site has lent to the plugins.

        Args:
            name: The name of it.

        Returns:
            The function or value.

        Raises:
            ValueError: If no site is being made yet.
        """
        if name not in self.__offered.lent:
            raise ValueError("add." + name + " can only be used when the pages are made, so use it inside a function")
        return self.__offered.lent[name]

    def __named(self, kind, function):
        """Add something that is used by its name.

        Args:
            kind: ``functions`` or ``filters``.
            function: The function.

        Returns:
            The function.

        Raises:
            ValueError: If it has no name of its own, or if the plugin may only listen.
        """
        self.__refuse_dev("a function" if kind == "functions" else "a filter")
        guarded = self.__guarded(function)
        name = getattr(function, "__name__", "")
        if not name.isidentifier():
            raise ValueError("a function needs a name, which is used in pages. Write it with def")
        before = self.__offered.origins.get((kind, name))
        if before:
            self.__offered.replaced.append(str(self.__origin) + ": " + name + " replaces the one in " + str(before))
        self.__offered.origins[kind, name] = self.__origin
        getattr(self.__offered, kind)[name] = guarded
        return function

    def __for_step(self, step, kind, is_on, allowed, functions):
        """Add a function for a step.

        Args:
            step: The name of the step.
            kind: ``hook`` or ``event``.
            is_on: Whether the settings let plugins have them.
            allowed: The steps to choose from.
            functions: The list to add the step and the function to.

        Returns:
            What takes the function, and gives it back.

        Raises:
            ValueError: If they are off, or if the step isn't one of those.
        """
        self.__refuse_late()
        if not isinstance(step, str):
            raise ValueError("name the step, such as @add." + kind + '("html")')
        if not is_on:
            raise ValueError("it wants to use " + kind + "s. If it may, write " + kind + "s: yes under plugins in ssss.yml")
        if step not in allowed:
            raise ValueError(step + (" can't be changed" if step in WATCHED else " isn't a step") + ". Choose one of "
                             + ", ".join(allowed))

        def take(function):
            """Add the function.

            Args:
                function: The function.

            Returns:
                The same function.
            """
            if kind == "event":
                functions.append((step, self.__without_lists(self.__guarded(function, step), WHEN_TOLD)))
            else:
                functions.append((step, self.__hook(function, step)))
            return function
        return take

    def __hook(self, function, step):
        """Make a hook tell which page its mistakes are for, also when it forgets to return the value.

        Args:
            function: The function of the plugin.
            step: The name of the step.

        Returns:
            The function to call in the step.
        """
        guarded = self.__guarded(function, step)
        if step not in STEPS_AFTER_THE_LISTS:
            guarded = self.__without_lists(guarded, "in a hook for " + step)

        def changed(value, page):
            """Call the hook.

            Args:
                value: The value of the step.
                page: The page.

            Returns:
                The new value.

            Raises:
                ValueError: If the hook raises an error, or returns another kind of value.
            """
            place = page + ": " if page else ""
            old_names = {*value} if isinstance(value, dict) else set()
            try:
                new = guarded(value, page)
            except ValueError as e:
                raise ValueError(place + str(e)) from e
            mistake = _mistake_in(new, type(value), old_names)
            if mistake:
                raise ValueError(place + str(self.__origin) + ", in " + step + ": it gave " + mistake)
            return new
        return changed

    def __without_lists(self, function, place):
        """Let a function be called where the lists of the site may not be ready.

        Args:
            function: The function.
            place: Where it is called, for the message if it asks for a list.

        Returns:
            A function that does the same.
        """
        @functools.wraps(function)
        def called(*arguments):
            """Call the function, and remember meanwhile where it is.

            Args:
                *arguments: What it gets.

            Returns:
                What it returns.
            """
            self.__offered.inside.append(place)
            try:
                return function(*arguments)
            finally:
                self.__offered.inside.pop()
        return called

    def __guarded(self, function, step=""):
        """Refuse what isn't a function, and let the others tell where their mistakes are.

        Args:
            function: What the plugin gave.
            step: The step that it is for, if there is one.

        Returns:
            The guarded function.

        Raises:
            ValueError: If it can't be called.
        """
        self.__refuse_late()
        if not callable(function):
            raise ValueError("a function is needed, not " + str(function))
        return self.__origin.guard(function, step)

    def __refuse_late(self):
        """Refuse what is added after the function ``plugin`` has ended.

        Raises:
            ValueError: If it has.
        """
        if not self.__is_open:
            raise ValueError("nothing can be added when the site is being built. Do it directly in plugin(add, settings)")

    def __refuse_dev(self, what):
        """Refuse what a plugin for ``dev`` may not do, since ``--serve`` must show what will be published.

        Args:
            what: What it wants to add.

        Raises:
            ValueError: If the plugin is for ``dev``.
        """
        if self.__only_watches:
            raise ValueError("it adds " + what + ", but a plugin under dev may only listen to events. Move it to production")


def _mistake_in(new, kind, old_names) -> str:
    """Tell what is wrong with a value that a hook returned.

    Args:
        new: The value.
        kind: The type that it must have.
        old_names: The names that it had, if it is a dict.

    Returns:
        What it is and what it should be. Empty if nothing is wrong.

    Example:
        >>> _mistake_in(None, str, set())
        'NoneType instead of str. Let it return the value'
        >>> _mistake_in({"title": "Tea", 5: "x"}, dict, {"title"}), _mistake_in("Tea", str, set())
        ('the name 5, which must be text', '')
    """
    if not isinstance(new, kind):
        return type(new).__name__ + " instead of " + kind.__name__ + ". Let it return the value"
    wrong = [name for name in new if not isinstance(name, str) and name not in old_names] if kind is dict else []
    return "the name " + repr(wrong[0]) + ", which must be text" if wrong else ""
