# Breadcrumbs

Breadcrumbs show where a page is, with links to the pages above it: *My Site > Docs > First Steps*. They are off until
you turn them on for the whole site in `ssss.yml`:

```yaml
site:
  breadcrumbs: yes
```

A page can make an exception in its [front matter](pages.md#front-matter). `no` hides them on that page. `yes` shows them there when the site has
them off:

```markdown
Title: Contact
Breadcrumbs: no
```

## What they show

- The site's `title`, which links to the front page. The front page itself has no breadcrumbs, and
  neither has a page that isn't made from Markdown, e.g. `404.html`.
- Every directory above the page that has an index page, e.g. `docs/index.md`. A directory without one is left out, since
  there is no page to link to.
- The page, without a link.

A page is called what its `Title` says, or else its `#` heading. If the text has none or uses Jinja2, the name of the file
or directory is used: `first-steps.md` becomes *First Steps*. Before 3.8.0, the heading wasn't used.

Search engines get the same list, as a `BreadcrumbList` in the `<head>`. `--no-seo` leaves that out.

## Change how they look, or where they are

`_templates/breadcrumbs.html` is their template. It gets the list `breadcrumbs`, where each item has a `title` and a `url`.
The list is empty when the page shows none.

`base.html` has a place for them above the content, the block `breadcrumbs`. A template can leave it empty and put them
somewhere else, e.g. below the content:

```html
{% extends "_templates/base.html" %}
{% block breadcrumbs %}{% endblock %}
{% block content %}
{% include "_templates/title.html" %}
{{ content_without_heading }}
{% if breadcrumbs %}{% include "_templates/breadcrumbs.html" %}{% endif %}
{% endblock %}
```

With an empty block and nothing else, no page that uses the template shows them, e.g. all pages in a directory. Search
engines still get the list; `Breadcrumbs: no` on a page removes both.

## Sites made with an older version

A site made before 3.6.0 has its own copies of the templates, so ssss doesn't change them. Either
[use the ones from ssss](templates.md#sites-made-before-360), or add the place to your `base.html`, first in `<main>`:

```html
{% block breadcrumbs %}{% if breadcrumbs %}{% include "_templates/breadcrumbs.html" %}{% endif %}{% endblock %}
```

For search engines, also copy the part that starts with `{%- if breadcrumbs %}` in the `<head>` of ssss's
[`base.html`](../ssss/scaffold/shared/_templates/base.html). If your `base.html` doesn't set `root`, write `site.url.rstrip('/')` in its place.
