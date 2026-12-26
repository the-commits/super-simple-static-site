# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import ast
import sys
import tomllib
import unittest
from importlib.metadata import packages_distributions
from pathlib import Path

ROOT = Path(__file__).parent.parent


def imported_by() -> dict:
    result = {}
    for path in (ROOT / "ssss").rglob("*.py"):
        module = path.relative_to(ROOT)
        result[module.as_posix()] = imports(module, path.read_text(encoding="utf-8"))
    return result


def imports(path, source) -> set[str]:
    names = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            package = path.parts[:-node.level] if node.level else ()
            origin = [*package, node.module] if node.module else package
            names |= {".".join([*origin, alias.name]) for alias in node.names}
    return names


def importers_of(package) -> list[str]:
    return sorted(path for path, names in imported_by().items()
                  if any(name == package or name.startswith(package + ".") for name in names))


def declared_dependencies() -> set[str]:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    return set(pyproject["tool"]["poetry"]["dependencies"]) - {"python"}


def imported_distributions() -> set[str]:
    modules = {name.split(".")[0] for names in imported_by().values() for name in names}
    distributions = packages_distributions()
    return {name.lower() for module in modules - sys.stdlib_module_names - {"ssss"} for name in distributions[module]}


class Architecture(unittest.TestCase):
    def test_relative_imports_are_seen(self):
        source = "from . import a\nfrom .b import c\nfrom ..d import e\nfrom f import g\nimport h.i\n"
        expected = {"ssss.render.a", "ssss.render.b.c", "ssss.d.e", "f.g", "h.i"}
        for name in ("page.py", "__init__.py"):
            self.assertEqual(imports(Path("ssss/render") / name, source), expected, name)

    def test_dependencies_are_exactly_what_is_imported(self):
        self.assertEqual(declared_dependencies(), imported_distributions())

    def test_staticjinja_is_not_used(self):
        self.assertNotIn("staticjinja", declared_dependencies())
        self.assertEqual(importers_of("staticjinja"), [])

    def test_only_the_engine_knows_jinja2(self):
        self.assertEqual(importers_of("jinja2"), ["ssss/render/engine.py"])

    def test_common_does_not_know_the_other_packages(self):
        for package in ("ssss.render", "ssss.configuration", "ssss.generate", "ssss.plugins", "ssss.serve"):
            self.assertEqual([path for path in importers_of(package) if path.startswith("ssss/common/")], [], package)

    def test_render_does_not_know_its_callers(self):
        for package in ("ssss.configuration", "ssss.generate", "ssss.serve"):
            self.assertEqual([path for path in importers_of(package) if path.startswith("ssss/render/")], [], package)

    def test_plugins_only_know_common_and_only_the_settings_know_plugins(self):
        for package in ("ssss.render", "ssss.configuration", "ssss.generate", "ssss.serve"):
            self.assertEqual([path for path in importers_of(package) if path.startswith("ssss/plugins/")], [], package)
        self.assertEqual([path for path in importers_of("ssss.plugins") if not path.startswith("ssss/plugins/")],
                         ["ssss/configuration/application.py", "ssss/configuration/plugins.py"])

    def test_only_the_program_knows_the_preview(self):
        self.assertEqual([path for path in importers_of("ssss.serve") if not path.startswith("ssss/serve/")],
                         ["ssss/__init__.py"])


if __name__ == "__main__":
    unittest.main()
