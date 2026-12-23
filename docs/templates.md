# Templates

A new site has no templates of its own. They come from ssss, so a new version of ssss also brings new features to the
site. **A file of the same name in the site is used instead**, so you only keep the files that you change.

## Change one

```bash
ssss --customize                # list the files
ssss --customize blog.j2        # copy one to site/source/_templates/blog.j2, and change it there
```

| File | What it is |
|---|---|
| `base.html` | The frame around every page: the `<head>`, and `<main>` |
| `default.j2` | The layout of a page |
| `blog.j2` | The layout of a post, and of the list of posts |
| `breadcrumbs.html` | [Breadcrumbs](breadcrumbs.md) |
| `sitemap.xml.j2`, `rss.xml.j2`, `llms.txt.j2` | The files that are generated in every build |
| `static/css/blades.min.css` | [Blades CSS](https://github.com/open-sveti/blades) |

Delete your file to get the one from ssss back.

A file can also build on the one it replaces, with `ssss/` first in the name, and change only a block of it. The rest then
follows new versions. This is `_templates/base.html`:

```html
{% extends "ssss/_templates/base.html" %}
{% block title %}{{ title | e }}{% endblock %}
```

A layout of your own can build on one from ssss. This is `_templates/__index.j2`, only for the start page:

```html
{% extends "_templates/base.html" %}
{% block content %}
<p>Welcome!</p>
{{ content }}
{% endblock %}
```

## Which layout a page gets

1. Yours: the page's own (`__<stem>.j2`), then its directory's (`<directory>.j2`), then your `default.j2`.
2. Those from ssss, in the same order.

So a `default.j2` of your own is the layout of every page that has no other layout of yours, also of the blog. Customize
`blog.j2` too if you want to keep that one.

## Stylesheets

A stylesheet from ssss is written to the build when a page links to it. If the site has a file of the same name, that one
is built.

Text files are rendered through Jinja2, also CSS, SVG and JavaScript. Put `{% raw %}` and `{% endraw %}` around code that
contains `{{`, `{%` or `{#`.

## Sites made before 3.6.0

They have copies of all the templates, and keep using them: nothing changes until you want it to. To get the templates
from ssss, delete the copies you haven't changed, all of them in `site/source/_templates/` and
`site/source/static/css/blades.min.css`. Then build, and look at the site.

- Keep `blog.j2` if you keep a `default.j2` of your own. Otherwise that becomes the layout of the blog too.
- A site made with `--scaffold --no-seo` also needs `seo: no` under `site:` in `ssss.yml`.
- A `base.html` from before 3.6.0 doesn't know `--no-seo` and `seo: no`. Use the one from ssss if you want them.
