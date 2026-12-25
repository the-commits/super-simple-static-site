# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Describe a module in a page, from its docstrings. The code is only read, never run."""

import ast
import re

from website.docstrings import as_markdown
from website.documents import as_plain, page

FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
DEFINITIONS = (*FUNCTIONS, ast.ClassDef)


def reference_of(module, source, address) -> str:
    """Write the page of a module.

    Args:
        module: Its name, such as ``ssss.render.route``.
        source: Its code.
        address: Where the code is shown, to link to its lines.

    Returns:
        The source of the page, with all public functions and classes.
    """
    tree = ast.parse(source)
    parts = [_described(node, "##", address) for node in _public(tree)]
    summary = summary_of(source)
    text = "\n\n".join(["# `" + module + "`", _words(tree), *parts])
    return page(module, as_plain(summary) or "The module " + module, text, module.rpartition(".")[0] or module)


def summary_of(source) -> str:
    """Find what a module says about itself.

    Args:
        source: Its code.

    Returns:
        The first line of its docstring. Empty if it has none.
    """
    return _words(ast.parse(source)).split("\n")[0]


def has_something_public(source) -> bool:
    """Tell if others can use something in a module.

    Args:
        source: Its code.

    Returns:
        True if there is a function or class whose name doesn't start with ``_``.
    """
    return bool(_public(ast.parse(source)))


def _public(node) -> list:
    """Find what is public in a module or class.

    Args:
        node: The module or class.

    Returns:
        Its functions and classes, in the order that they are written.
    """
    return [child for child in node.body if isinstance(child, DEFINITIONS) and not child.name.startswith("_")]


def _described(node, level, address) -> str:
    """Describe a function or class, and the methods of a class.

    Args:
        node: The function or class.
        level: The signs of its heading, such as ``##``.
        address: Where the code is shown.

    Returns:
        The description, as Markdown.
    """
    parts = [level + " `" + node.name + "`", "```python\n" + _signature(node) + "\n```", _words(node), _how_it_is_made(node),
             "[Source](" + address + "#L" + str(node.lineno) + ")"]
    methods = [_described(method, level + "#", address) for method in _public(node)] if isinstance(node, ast.ClassDef) else []
    return "\n\n".join(part for part in [*parts, *methods] if part)


def _how_it_is_made(node) -> str:
    """Describe what a class takes.

    Args:
        node: A function or class.

    Returns:
        What ``__init__`` of the class says. Empty for a function, and for a class without it.
    """
    start = next((child for child in node.body if getattr(child, "name", "") == "__init__"), None)
    return _words(start) if start else ""


def _signature(node) -> str:
    """Write how something is called.

    Args:
        node: The function or class.

    Returns:
        The first line of a function, or of a class together with how it is made. Decorators come above it, since a property
        isn't called.
    """
    above = "".join("@" + ast.unparse(decorator) + "\n" for decorator in node.decorator_list)
    if isinstance(node, FUNCTIONS):
        start = "async def " if isinstance(node, ast.AsyncFunctionDef) else "def "
        gives = " -> " + ast.unparse(node.returns) if node.returns else ""
        return above + start + node.name + "(" + _arguments(node) + ")" + gives
    parents = ", ".join(map(ast.unparse, node.bases))
    made_with = next((_arguments(child) for child in node.body if getattr(child, "name", "") == "__init__"), "")
    return above + "class " + node.name + ("(" + parents + ")" if parents else "") + (
        "\n\n" + node.name + "(" + made_with + ")" if made_with else "")


def _arguments(function) -> str:
    """Write the arguments of a function.

    Args:
        function: The function.

    Returns:
        The arguments with their default values, without ``self``.
    """
    return re.sub(r"^self(, |$)", "", ast.unparse(function.args))


def _words(node) -> str:
    """Find what something says about itself.

    Args:
        node: The module, function or class.

    Returns:
        Its docstring as Markdown, or an empty text.
    """
    return as_markdown(ast.get_docstring(node) or "")
