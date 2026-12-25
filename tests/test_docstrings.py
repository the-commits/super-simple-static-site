# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import ast
import doctest
import importlib
import pkgutil
import re
import unittest

import ssss
from tests.test_rules import gives_a_value, sources

FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
SECTION = re.compile(r"^(Args|Returns|Yields|Raises|Example):$", re.MULTILINE)
ENTRY = re.compile(r"^    (\*{0,2}\w+)(?: \([^)]*\))?: \S", re.MULTILINE)


def sections(docstring) -> dict:
    summary, *rest = SECTION.split(docstring)
    return {"summary": summary.strip()} | dict(zip(rest[::2], rest[1::2]))


def entries(section) -> list[str]:
    return ENTRY.findall(section.strip("\n"))


def arguments(function) -> list[str]:
    given = function.args
    names = [argument.arg for argument in (*given.posonlyargs, *given.args, *given.kwonlyargs)]
    several = ["*" * stars + argument.arg for stars, argument in ((1, given.vararg), (2, given.kwarg)) if argument]
    return [name for name in names + several if name not in ("self", "cls")]


def own_nodes(function) -> list:
    found, waiting = [], list(function.body)
    while waiting:
        node = waiting.pop()
        found.append(node)
        if not isinstance(node, (*FUNCTIONS, ast.ClassDef, ast.Lambda)):
            waiting += ast.iter_child_nodes(node)
    return found


def raised(function) -> set[str]:
    calls = [node.exc for node in own_nodes(function) if isinstance(node, ast.Raise) and node.exc]
    names = {call.func.id for call in calls if isinstance(call, ast.Call) and isinstance(call.func, ast.Name)}
    return {name for name in names if name[0].isupper()}


def yields(function) -> bool:
    return any(isinstance(node, (ast.Yield, ast.YieldFrom)) for node in own_nodes(function))


def faults_of_function(function, docstring) -> list[str]:
    said = sections(docstring)
    faults = []
    if entries(said.get("Args", "")) != arguments(function):
        faults.append("Args must be " + ", ".join(arguments(function)))
    if ("Yields" if yields(function) else "Returns") not in said and (yields(function) or gives_a_value(function)):
        faults.append("says nothing about what it gives back")
    if raised(function) - set(entries(said.get("Raises", ""))):
        faults.append("Raises must have " + ", ".join(sorted(raised(function))))
    return faults


def faults_of(node) -> list[str]:
    docstring = ast.get_docstring(node)
    if not docstring:
        return ["has no docstring"]
    first = docstring.split("\n")[0]
    faults = [] if first.endswith((".", ":")) else ["the first line must be a sentence"]
    return faults + (faults_of_function(node, docstring) if isinstance(node, FUNCTIONS) else [])


def faults_in(texts) -> list[str]:
    kinds = (ast.Module, ast.ClassDef, *FUNCTIONS)
    return [name + ":" + str(getattr(node, "lineno", 1)) + " " + getattr(node, "name", "the module") + ": " + fault
            for name, text in texts.items() for node in ast.walk(ast.parse(text)) if isinstance(node, kinds)
            for fault in faults_of(node)]


def modules() -> list:
    names = [module.name for module in pkgutil.walk_packages(ssss.__path__, "ssss.") if not module.name.endswith("__main__")]
    return [ssss, *map(importlib.import_module, names)]


class Docstrings(unittest.TestCase):
    maxDiff = None

    def test_all_code_has_them(self):
        self.assertEqual(faults_in(sources("ssss", "scripts")), [])

    def test_their_examples_are_true(self):
        results = [doctest.testmod(module) for module in modules()]
        self.assertEqual(sum(result.failed for result in results), 0)
        self.assertGreater(sum(result.attempted for result in results), 30)


class Faults(unittest.TestCase):
    def faults(self, docstring, function="def f(a, *b):\n    {}\n    raise ValueError(a) if b else a\n"):
        return faults_in({"x": '"""A module."""\n' + function.format('"""' + docstring + '"""')})

    def test_a_missing_one(self):
        self.assertEqual(faults_in({"x": "class A:\n    pass\n"}),
                         ["x:1 the module: has no docstring", "x:1 A: has no docstring"])

    def test_what_is_not_said(self):
        function = "def f(a, *b):\n    {}\n    if b:\n        raise ValueError(a)\n    return a\n"
        self.assertEqual(self.faults("Do it", function), [
            "x:2 f: the first line must be a sentence", "x:2 f: Args must be a, *b",
            "x:2 f: says nothing about what it gives back", "x:2 f: Raises must have ValueError"])

    def test_a_good_one(self):
        function = "def f(a, *b):\n    {}\n    if b:\n        raise ValueError(a)\n    yield a\n"
        docstring = ("Do it.\n\n    Args:\n        a: One.\n        *b (int): More.\n\n    Yields:\n        a.\n\n"
                     "    Raises:\n        ValueError: If b.\n    ")
        self.assertEqual(self.faults(docstring, function), [])


if __name__ == "__main__":
    unittest.main()
