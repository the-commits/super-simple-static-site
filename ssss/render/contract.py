# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>


class Value:
    def value(self):
        raise NotImplementedError("Must be implemented by subclass.")

    def __eq__(self, other):
        return type(self) is type(other) and self.value() == other.value()

    def __hash__(self):
        return hash((type(self), self.value()))

    def __str__(self):
        return str(self.value())


class Specification:
    def is_satisfied_by(self, name):
        raise NotImplementedError("Must be implemented by subclass.")


class Route:
    def published(self, name):
        raise NotImplementedError("Must be implemented by subclass.")

    def page_url(self, published):
        raise NotImplementedError("Must be implemented by subclass.")


class Rule(Specification):
    def output(self, published):
        raise NotImplementedError("Must be implemented by subclass.")

    def meta(self, site, name):
        raise NotImplementedError("Must be implemented by subclass.")

    def render(self, site, name):
        raise NotImplementedError("Must be implemented by subclass.")


class Engine:
    def names(self):
        raise NotImplementedError("Must be implemented by subclass.")

    def get(self, name):
        raise NotImplementedError("Must be implemented by subclass.")

    def parse(self, text):
        raise NotImplementedError("Must be implemented by subclass.")
