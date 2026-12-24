# Agent-ready sites (beta)

ssss can also write what AI agents look for on a site. This is a **beta feature and off by default**: the conventions
are young, so what it writes can change in any release. Without it, nothing in the build is different.

Turn it on for one build with `ssss --agent-ready`, or for every build in `ssss.yml`:

```yaml
agent_ready: true

site:
  url: https://example.com
  content_signal:
    search: yes
    ai-input: yes
    ai-train: no
```

## What it writes

| File | Content |
|---|---|
| `<page>.md` beside every page made from Markdown | The page as Markdown, with title, description, dates and address first. A file of your own with that name is kept instead |
| `.well-known/agent-skills/index.json` | A list with one skill, `read-site`, which tells agents how to find and read the pages |
| `.well-known/ai-catalog.json` | The same skill, for agents that look here instead |

It also adds to files that the site has already:

- `llms.txt` links to the Markdown pages
- `robots.txt` points to the catalog, and says how the content may be used when `content_signal` is set
- `base.html` links to the page's Markdown and to the catalog

`url` must be the site's full, public address. Agents look for `robots.txt` and `.well-known` at the root of the host, so
they don't find them on a site in a subdirectory such as `https://example.com/blog`. Publish the directory `.well-known` too: some tools skip names that start with
a dot.

## Content signals

`content_signal` tells AI services what you allow. It is a request, not a lock. ssss never chooses for you: a signal
that you leave out isn't written.

| Signal | Allows |
|---|---|
| `search` | Showing the page in search results |
| `ai-input` | Using the page to answer a question, with it as the source |
| `ai-train` | Training AI models with the page |

## Sites made with an older version

A site made before 3.6.0 has its own copies of the templates, so ssss doesn't change them. Either
[use the ones from ssss](templates.md#sites-made-before-360), or add the links to the `<head>` in your `base.html`:

```html
{%- if markdown_url %}
<link rel="alternate" type="text/markdown" href="{{ site.url.rstrip('/') }}{{ markdown_url }}">
<link rel="ai-catalog" href="{{ site.url.rstrip('/') }}/.well-known/ai-catalog.json">
{%- endif %}
```

In `llms.txt.j2`, change `{{ page.url }}` in the address to `{{ page.markdown_url or page.page_url }}`. `markdown_url` is empty
for pages that aren't made from Markdown.

## Test the site

[Is Your Site Agent-Ready?](https://isitagentready.com) scans a published site. Some of its checks need more than files:

- **Link headers** and **Markdown when an agent asks for it** need a web server that can be set up to do so.
- **DNS** checks need records at your DNS provider.
- **API, MCP, sign-in and payment** checks are for sites that have such services. ssss doesn't write files for them,
  since they would promise something that a static site doesn't have.
