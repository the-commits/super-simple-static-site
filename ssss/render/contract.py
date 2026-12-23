# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>


class Value:
    """Something that is equal by what it holds."""

    def value(self):
        raise NotImplementedError("Must be implemented by subclass.")

    def __eq__(self, other):
        return type(self) is type(other) and self.value() == other.value()

    def __hash__(self):
        return hash((type(self), self.value()))

    def __str__(self):
        return str(self.value())


class Specification:
    """A yes/no question about the name of a source file."""

    def is_satisfied_by(self, name):
        raise NotImplementedError("Must be implemented by subclass.")


class Route:
    """Where a source file is published, and which source file is behind a published one."""

    def published(self, name):
        raise NotImplementedError("Must be implemented by subclass.")

    def source(self, name):
        raise NotImplementedError("Must be implemented by subclass.")

    def page_url(self, published):
        """The address a published page names as its own."""
        raise NotImplementedError("Must be implemented by subclass.")


class Rule(Specification):
    """A specification that knows how to render what satisfies it."""

    def output(self, published):
        """The name of the built file."""
        raise NotImplementedError("Must be implemented by subclass.")

    def meta(self, path, encoding):
        """What a source file says about itself."""
        raise NotImplementedError("Must be implemented by subclass.")

    def render(self, site, name):
        raise NotImplementedError("Must be implemented by subclass.")


class Engine:
    """Turns text, or a named source file, into a template."""

    def names(self):
        raise NotImplementedError("Must be implemented by subclass.")

    def get(self, name):
        raise NotImplementedError("Must be implemented by subclass.")

    def parse(self, text):
        raise NotImplementedError("Must be implemented by subclass.")
