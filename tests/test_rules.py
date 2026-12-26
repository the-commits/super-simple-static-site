# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import ast
import io
import re
import tokenize
import unittest
from pathlib import Path

from ssss.common.steps import CHANGED, WATCHED

ROOT = Path(__file__).parent.parent
EXAMPLE = re.compile(r"^```.*?^```$", re.DOTALL | re.MULTILINE)
LINK = re.compile(r"\]\((?!\w+:|\{)([^)#\s]+)")
PUBLISHED = re.compile(r"github\.com/the-commits/super-simple-static-site/blob/main/([^)#\s]+)")
LICENSE = "AGPL-3.0-or-later"
LICENSE_LINE = "# SPDX-License-Identifier: " + LICENSE
LONGEST_FUNCTION = 25
LONGEST_MODULE = 200
LONGEST_README = 80
HAVE_DOCSTRINGS = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
COMMENT_THAT_TOOLS_READ = re.compile(r"#!.*|# SPDX-License-Identifier: \S+|# Copyright \(C\) .*|# noqa(: [A-Z]+\d+)?")


def is_python(path) -> bool:
    return path.is_file() and (path.suffix == ".py" or path.read_bytes().startswith(b"#!/usr/bin/env python"))


def sources(*directories) -> dict:
    paths = (path for directory in directories for path in sorted((ROOT / directory).rglob("*")) if is_python(path))
    return {path.relative_to(ROOT).as_posix(): path.read_text(encoding="utf-8") for path in paths}


def places(texts, kinds, is_wrong) -> list[str]:
    return [name + ":" + str(getattr(node, "lineno", 1)) for name, text in texts.items()
            for node in ast.walk(ast.parse(text)) if isinstance(node, kinds) and is_wrong(node)]


def length(function) -> int:
    return function.end_lineno - function.lineno + 1 - len(lines_of_docstrings(function))


def lines_of_docstrings(node) -> set[int]:
    return {line for inner in ast.walk(node) for text in docstring_of(inner)
            for line in range(text.lineno, text.end_lineno + 1)}


def docstring_of(node) -> list:
    return node.body[:1] if isinstance(node, HAVE_DOCSTRINGS) and ast.get_docstring(node) else []


def lines_of_code(text) -> int:
    return len(text.splitlines()) - len(lines_of_docstrings(ast.parse(text)))


def loose_texts(text) -> list:
    tree = ast.parse(text)
    docstrings = [docstring for node in ast.walk(tree) for docstring in docstring_of(node)]
    return [node for node in ast.walk(tree) if isinstance(node, ast.Expr) and is_text(node) and node not in docstrings]


def is_text(expression) -> bool:
    return isinstance(expression.value, ast.Constant) and isinstance(expression.value.value, str)


def gives_a_value(function) -> bool:
    return any(isinstance(node, ast.Return) and node.value is not None for node in ast.walk(function))


def comments(text) -> list:
    return [token for token in tokenize.generate_tokens(io.StringIO(text).readline) if token.type == tokenize.COMMENT]


class Rules(unittest.TestCase):
    def test_all_code_is_seen(self):
        seen = sources("ssss", "scripts", "tests")
        for name in ("ssss/__init__.py", "scripts/lower-css", "scripts/npm/archive.py", "tests/test_rules.py"):
            self.assertIn(name, seen)

    def test_a_function_does_one_thing(self):
        functions = (ast.FunctionDef, ast.AsyncFunctionDef)
        self.assertEqual(places(sources("ssss", "scripts"), functions, lambda f: length(f) > LONGEST_FUNCTION), [])

    def test_a_file_has_one_job(self):
        long = [name for name, text in sources("ssss", "scripts").items() if lines_of_code(text) > LONGEST_MODULE]
        self.assertEqual(long, [])

    def test_names_explain_the_code(self):
        texts = sources("ssss", "scripts", "tests")
        self.assertEqual([name for name, text in texts.items() if loose_texts(text)], [])
        self.assertEqual([name + ":" + str(comment.start[0]) for name, text in texts.items() for comment in comments(text)
                          if not COMMENT_THAT_TOOLS_READ.fullmatch(comment.string)], [])

    def test_docstrings_are_not_code(self):
        text = '"""A.\n\nB.\n"""\n\n\ndef f():\n    """C.\n\n    D.\n    """\n    return 1\n    "loose"\n'
        self.assertEqual((lines_of_code(text), length(ast.parse(text).body[1]), len(loose_texts(text))), (5, 3, 1))

    def test_every_file_tells_its_license(self):
        texts = sources("ssss", "scripts", "tests")
        self.assertEqual([name for name, text in texts.items() if LICENSE_LINE not in text.splitlines()[:3]], [])
        self.assertIn('license = "' + LICENSE + '"', (ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertIn("GNU AFFERO GENERAL PUBLIC LICENSE", (ROOT / "LICENSE").read_text(encoding="utf-8"))

    def test_functions_tell_what_they_return(self):
        silent = [name + ":" + str(node.lineno) for name, text in sources("ssss").items()
                  for node in ast.parse(text).body
                  if isinstance(node, ast.FunctionDef) and gives_a_value(node) and node.returns is None]
        self.assertEqual(silent, [])

    def test_links_between_documents_work(self):
        documents = [ROOT / "README.md", ROOT / "CONTRIBUTING.md", *(ROOT / "docs").glob("*.md")]
        for path in documents:
            text = EXAMPLE.sub("", path.read_text(encoding="utf-8"))
            files = [path.parent / link for link in LINK.findall(text)] + [ROOT / file for file in PUBLISHED.findall(text)]
            self.assertEqual([str(file) for file in files if not file.exists()], [])

    def test_everything_that_people_can_use_is_documented(self):
        blocks = re.findall(r"{%-? block (\w+)", self.text("ssss/scaffold/shared/_templates/base.html"))
        settings = re.findall(r'settings\.get\("(\w+)"', self.text("ssss/configuration/settings.py"))
        flags = re.findall(r'"(--[\w-]+)"', self.text("ssss/configuration/arguments.py"))
        for document, names in (("docs/templates.md", blocks), ("docs/settings.md", settings), ("docs/commands.md", flags)):
            text = self.text(document)
            self.assertGreater(len(names), 5)
            missing = [name for name in names if not re.search(r"^\|.*`" + name + r"\b.*`.*\|", text, re.MULTILINE)]
            self.assertEqual(missing, [], document)

    def text(self, name) -> str:
        return (ROOT / name).read_text(encoding="utf-8")

    def test_the_readme_has_full_addresses_because_pypi_shows_it_too(self):
        self.assertEqual(LINK.findall((ROOT / "README.md").read_text(encoding="utf-8")), [])

    def test_the_readme_has_only_what_is_needed_to_start(self):
        self.assertLessEqual(len(self.text("README.md").splitlines()), LONGEST_README)

    def test_text_is_joined_with_plus(self):
        self.assertEqual(places(sources("ssss", "scripts", "tests"), ast.JoinedStr, lambda _: True), [])


class StepsOfABuild(unittest.TestCase):
    def test_the_steps_in_the_code_are_those_that_can_be_chosen(self):
        code = {name: ast.parse(text) for name, text in sources("ssss").items() if name != "ssss/common/steps.py"}
        nodes = [node for tree in code.values() for node in ast.walk(tree)]
        run = {call.args[0].value for call in nodes if isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)
               and call.func.attr in ("run", "tell") and "steps" in ast.unparse(call.func.value).lower()
               and call.args and isinstance(call.args[0], ast.Constant)}
        words = {node.value for node in nodes if isinstance(node, ast.Constant) and isinstance(node.value, str)}
        self.assertGreater(len(run), 10)
        self.assertEqual(run - {*CHANGED, *WATCHED}, set())
        self.assertEqual({*CHANGED, *WATCHED} - words, set())

    def test_the_documentation_names_them_all(self):
        guide = (ROOT / "docs/how-it-works.md").read_text(encoding="utf-8")
        part = guide.split("## The steps of a build")[1].split("\n## ")[0]
        changed, watched = part.split("can only be watched")
        self.assertEqual(re.findall(r"^\| `(\w+)` \|", changed, re.MULTILINE), list(CHANGED))
        self.assertEqual(re.findall(r"^\| `(\w+)` \|", watched, re.MULTILINE), list(WATCHED))


if __name__ == "__main__":
    unittest.main()
