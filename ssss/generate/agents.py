# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""The files for AI agents, which are written when a site is ``agent_ready``.

They are a skill that tells how to read the site, an index of skills, and a catalog that leads to the skill. ``robots.txt`` has
the address of the catalog, and says what the content may be used for.
"""

import hashlib
import json
from urllib.parse import urlsplit

from ssss.common.application.variables import application_default_agent_skill_content
from ssss.common.md.front_matter import front_matter
from ssss.render import JinjaEngine

SIGNALS = ("search", "ai-input", "ai-train")
SKILL_NAME = "read-site"
SKILLS = "/.well-known/agent-skills/"
SKILL = SKILLS + SKILL_NAME + "/SKILL.md"
CATALOG = "/.well-known/ai-catalog.json"
AGENT_FILES = (SKILL, SKILLS + "index.json", CATALOG)


def content_signal(chosen) -> str:
    """Write what the content of a site may be used for, as ``robots.txt`` has it.

    Args:
        chosen: The setting ``content_signal``: True or False for each of ``search``, ``ai-input`` and ``ai-train``. Any of
            them may be missing, and so may the whole setting.

    Returns:
        The signals with ``yes`` or ``no``, always in the same order. What the site doesn't mention is left out, since only the
        owner can decide it. Empty if nothing is chosen.

    Raises:
        ValueError: If the setting is something else than names and values, has another name, or a value that isn't yes or no.

    Example:
        >>> content_signal({"ai-train": False, "search": True}), content_signal(None)
        ('search=yes, ai-train=no', '')
    """
    if not chosen:
        return ""
    if not isinstance(chosen, dict) or set(chosen) - set(SIGNALS) or not all(isinstance(v, bool) for v in chosen.values()):
        raise ValueError("content_signal must say yes or no to " + ", ".join(SIGNALS) + ": " + str(chosen))
    return ", ".join(name + "=" + ("yes" if chosen[name] else "no") for name in SIGNALS if name in chosen)


def check_agent_settings(site):
    """Refuse settings that the files for agents can't be made from. It is done before the output is emptied.

    Args:
        site: The settings of the site, with ``url`` and ``content_signal``. Both may be missing.

    Raises:
        ValueError: If ``url`` isn't a full address, or ``content_signal`` can't be used.
    """
    if not _host(site.get("url")):
        raise ValueError("agent_ready needs the full address of the site as url, e.g. https://example.com, not "
                         + str(site.get("url")))
    content_signal(site.get("content_signal"))


def _host(url) -> str | None:
    """Find the host in an address.

    Args:
        url: The address. It may be ``None`` or something else that isn't text.

    Returns:
        The host in small letters, without port. ``None`` if the address doesn't start with ``http://`` or ``https://``, has no
        host, or can't be read.

    Example:
        >>> _host("https://Example.com:8000/tea"), _host("example.com"), _host(None)
        ('example.com', None, None)
    """
    try:
        parts = urlsplit(str(url))
    except ValueError:
        return None
    return parts.hostname if parts.scheme in ("http", "https") else None


def generate_agent_files(outpath, site, has, steps):
    """Write the skill, the index of skills and the catalog.

    Args:
        outpath: Where the site is built, as a ``Path``.
        site: The texts of the site, by name. All values must be text. ``title``, ``description`` and ``url`` are needed, and
            ``url`` must have a host and no slash last.
        has: Which other files the site has: True or False for ``llms``, ``feed``, ``sitemap`` and ``start``, the Markdown copy
            of the start page. The skill only mentions those that are there.
        steps: The ``Steps`` of the build. The index has the checksum of the skill as the hooks want it.

    Raises:
        OSError: If a file can't be written.
    """
    site = {key: " ".join(text.split()) for key, text in site.items()} | {"host": _host(site["url"])}
    summary = "Find and read the pages of " + site["title"] + " (" + site["url"] + ") as Markdown."
    skill = _write(outpath, SKILL, steps, lambda: _skill(site, has, summary))
    _write(outpath, SKILLS + "index.json", steps, lambda: _json(_index_of_skills(site, summary, skill)))
    _write(outpath, CATALOG, steps, lambda: _json(_catalog(site, summary)))


def _skill(site, has, summary) -> str:
    """Write the skill: what an agent should do to find and read the pages.

    Args:
        site: The texts of the site, each on one line.
        has: Which other files the site has.
        summary: What the skill is for, in one sentence.

    Returns:
        The content of the file: front matter with the name and the summary, and then Markdown.
    """
    body = JinjaEngine().parse(application_default_agent_skill_content()).render(site, has=has)
    return front_matter({"name": SKILL_NAME, "description": summary}) + "\n" + body + "\n"


def _index_of_skills(site, summary, skill) -> dict:
    """Describe the skill in the form that agents look for.

    Args:
        site: The texts of the site.
        summary: What the skill is for.
        skill: The content of the file with the skill. Its checksum is in the index, so it must be exactly what is written.

    Returns:
        The index, to be written as JSON.
    """
    return {
        "$schema": "https://schemas.agentskills.io/discovery/0.2.0/schema.json",
        "skills": [{
            "name": SKILL_NAME,
            "type": "skill-md",
            "description": summary,
            "url": site["url"] + SKILL,
            "digest": "sha256:" + hashlib.sha256(skill.encode("utf-8")).hexdigest(),
        }],
    }


def _catalog(site, summary) -> dict:
    """Describe the site and its skill in the form of an AI catalog.

    Args:
        site: The texts of the site, with its ``host``.
        summary: What the skill is for.

    Returns:
        The catalog, to be written as JSON.
    """
    return {
        "specVersion": "0.9",
        "host": {"displayName": site["title"], "identifier": site["host"]},
        "entries": [{
            "identifier": "urn:air:" + site["host"] + ":" + SKILL_NAME + ":skill",
            "displayName": SKILL_NAME,
            "type": "application/agent-skills+md",
            "url": site["url"] + SKILL,
            "description": summary,
            "representativeQueries": ["what is on " + site["host"], "read a page of " + site["title"]],
        }],
    }


def _json(value) -> str:
    r"""Write a value as JSON for a file.

    Args:
        value: The value.

    Returns:
        The JSON, on several lines and with a line ending last.

    Example:
        >>> _json({"name": "tea"})
        '{\n  "name": "tea"\n}\n'
    """
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def _write(outpath, address, steps, make) -> str:
    """Write a file at an address of the site in UTF-8, and make the directories that it needs.

    Args:
        outpath: Where the site is built, as a ``Path``.
        address: The address from the root of the site, with a slash first.
        steps: The ``Steps`` of the build.
        make: A function without arguments that gives the text.

    Returns:
        The text that is written, as the hooks want it.

    Raises:
        OSError: If the file can't be written.
    """
    name = address.lstrip("/")
    text = steps.run("write", name, make)
    path = outpath / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))
    return text
