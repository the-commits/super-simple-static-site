# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""The interfaces of the rendering: what a value, a specification, a route, a rule and an engine must be able to do.

The rest of the rendering uses these methods, and seldom needs to know which class it has got. There is one exception: only the
files of a ``MarkdownRule`` count as pages in lists of posts, see ``Site.is_page``. A method that a subclass lacks raises
``NotImplementedError``.
"""


class Value:
    """Something that is only what it holds, such as the name of a file.

    Two values are equal if they have the same class and hold the same. A value can be in a set, and be a key in a dict.
    """

    def value(self):
        """Give what it holds, in the form that the class stands for.

        Returns:
            The value. In ssss it is a text.

        Raises:
            NotImplementedError: If the subclass lacks it.
        """
        raise NotImplementedError("Must be implemented by subclass.")

    def __eq__(self, other):
        """Compare with something else.

        Args:
            other: Anything.

        Returns:
            True if it has the same class, not only a related one, and holds the same.
        """
        return type(self) is type(other) and self.value() == other.value()

    def __hash__(self):
        """Make a number that is the same for equal values.

        Returns:
            The number.
        """
        return hash((type(self), self.value()))

    def __str__(self):
        """Write the value as text.

        Returns:
            The text.
        """
        return str(self.value())


class Specification:
    """A question about a source file, with yes or no as the answer."""

    def is_satisfied_by(self, name):
        """Tell if a file is of this kind.

        Args:
            name: The path of the file, counted from the source.

        Returns:
            True if it is.

        Raises:
            NotImplementedError: If the subclass lacks it.
        """
        raise NotImplementedError("Must be implemented by subclass.")


class Route:
    """Decides where pages are published, and what their addresses are.

    A page has a name in the source, and a name where it is published. They differ when the blog has an address of its own.
    The settings and the special files also need the address of the blog, from ``BlogRoute.url``, which isn't a part of this
    interface.
    """

    def published(self, name):
        """Find where a source file is published.

        Args:
            name: The path of the file, counted from the source.

        Returns:
            The path in the built site, as text. It still has the extension of the source file.

        Raises:
            NotImplementedError: If the subclass lacks it.
        """
        raise NotImplementedError("Must be implemented by subclass.")

    def page_url(self, published):
        """Find the address to link to.

        Args:
            published: The path from ``published``, or that of the built file. The extension doesn't matter.

        Returns:
            The address from the root of the site, with a slash first.

        Raises:
            NotImplementedError: If the subclass lacks it.
        """
        raise NotImplementedError("Must be implemented by subclass.")


class Rule(Specification):
    """Says what becomes of one kind of source file.

    ``Site`` asks its rules in order, and the first that is satisfied by a file takes care of it.
    """

    def output(self, published):
        """Find which file a source file is written to.

        Args:
            published: The path where the source file is published, from ``Route.published``.

        Returns:
            The path in the built site, as a ``Value``.

        Raises:
            NotImplementedError: If the subclass lacks it.
        """
        raise NotImplementedError("Must be implemented by subclass.")

    def meta(self, site, name):
        """Read what a file says about itself.

        Args:
            site: The ``Site``.
            name: The source file.

        Returns:
            The front matter as a dict with keys in lower case. Empty for a kind of file that has none.

        Raises:
            NotImplementedError: If the subclass lacks it.
        """
        raise NotImplementedError("Must be implemented by subclass.")

    def render(self, site, name):
        """Write the file, or files, that a source file becomes.

        Args:
            site: The ``Site``. It has the settings, the templates, and the output to write to.
            name: The source file.

        Raises:
            NotImplementedError: If the subclass lacks it.
        """
        raise NotImplementedError("Must be implemented by subclass.")


class Engine:
    """Finds and reads templates.

    A template that it gives has a method ``render``, which takes variables and gives the finished text.
    """

    def names(self):
        """List the files of the source.

        Returns:
            Their paths, counted from the source.

        Raises:
            NotImplementedError: If the subclass lacks it.
        """
        raise NotImplementedError("Must be implemented by subclass.")

    def get(self, name):
        """Read a file as a template.

        Args:
            name: Its path, counted from the source.

        Returns:
            The template.

        Raises:
            NotImplementedError: If the subclass lacks it.
        """
        raise NotImplementedError("Must be implemented by subclass.")

    def parse(self, text):
        """Make a template of a text.

        Args:
            text: What would be in the file.

        Returns:
            The template.

        Raises:
            NotImplementedError: If the subclass lacks it.
        """
        raise NotImplementedError("Must be implemented by subclass.")
