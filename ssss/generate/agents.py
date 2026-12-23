# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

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


def content_signal(chosen) -> str:
    """What the owner allows AI services to do, for robots.txt. Empty when nothing is chosen, never a guess."""
    if not chosen:
        return ""
    if not isinstance(chosen, dict) or set(chosen) - set(SIGNALS) or not all(isinstance(v, bool) for v in chosen.values()):
        raise ValueError("content_signal must say yes or no to " + ", ".join(SIGNALS) + ": " + str(chosen))
    return ", ".join(name + "=" + ("yes" if chosen[name] else "no") for name in SIGNALS if name in chosen)


def check_agent_settings(site):
    """Refuse, before anything is built, settings that would make the files point nowhere."""
    if not _host(site.get("url")):
        raise ValueError("agent_ready needs the full address of the site as url, e.g. https://example.com, not "
                         + str(site.get("url")))
    content_signal(site.get("content_signal"))


def _host(url):
    try:
        parts = urlsplit(str(url))
    except ValueError:
        return None
    return parts.hostname if parts.scheme in ("http", "https") else None


def generate_agent_files(outpath, site, has):
    """Write the skill that tells agents how to read the site, and the two files that point to it.

    ``has`` says which of the files that the skill mentions the site has.
    """
    site = {key: " ".join(text.split()) for key, text in site.items()}
    url, host = site["url"], _host(site["url"])
    summary = "Find and read the pages of " + site["title"] + " (" + url + ") as Markdown."
    body = JinjaEngine().parse(application_default_agent_skill_content()).render(site, has=has)
    skill = (front_matter({"name": SKILL_NAME, "description": summary}) + "\n" + body + "\n").encode("utf-8")

    _write(outpath, SKILL, skill)
    _write(outpath, SKILLS + "index.json", _json({
        "$schema": "https://schemas.agentskills.io/discovery/0.2.0/schema.json",
        "skills": [{
            "name": SKILL_NAME,
            "type": "skill-md",
            "description": summary,
            "url": url + SKILL,
            "digest": "sha256:" + hashlib.sha256(skill).hexdigest(),
        }],
    }))
    _write(outpath, CATALOG, _json({
        "specVersion": "0.9",
        "host": {"displayName": site["title"], "identifier": host},
        "entries": [{
            "identifier": "urn:air:" + host + ":" + SKILL_NAME + ":skill",
            "displayName": SKILL_NAME,
            "type": "application/agent-skills+md",
            "url": url + SKILL,
            "description": summary,
            "representativeQueries": ["what is on " + host, "read a page of " + site["title"]],
        }],
    }))


def _json(value) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def _write(outpath, address, content):
    path = outpath / address.lstrip("/")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
