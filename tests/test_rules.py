# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import ast
import io
import re
import tokenize
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
LONGEST_FUNCTION = 25
LONGEST_MODULE = 200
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
    return function.end_lineno - function.lineno + 1


def is_text(expression) -> bool:
    return isinstance(expression.value, ast.Constant) and isinstance(expression.value.value, str)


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
        long = [name for name, text in sources("ssss", "scripts").items() if len(text.splitlines()) > LONGEST_MODULE]
        self.assertEqual(long, [])

    def test_names_explain_the_code(self):
        texts = sources("ssss", "scripts", "tests")
        self.assertEqual(places(texts, ast.Expr, is_text), [])
        self.assertEqual([name + ":" + str(comment.start[0]) for name, text in texts.items() for comment in comments(text)
                          if not COMMENT_THAT_TOOLS_READ.fullmatch(comment.string)], [])

    def test_text_is_joined_with_plus(self):
        self.assertEqual(places(sources("ssss", "scripts", "tests"), ast.JoinedStr, lambda _: True), [])


if __name__ == "__main__":
    unittest.main()
