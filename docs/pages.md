# Pages

Every file in `site/source/` is built:

- **Markdown files become pages.** `site/source/about.md` becomes `/about.html`.
- **Any other text file,** such as a stylesheet, is rendered through [Jinja2](https://jinja.palletsprojects.com) and keeps its name.
- **Images and other binary files** are copied unchanged.
- **Names that start with `_` or `.`** are skipped, both files and directories. So `_draft.md` isn't published.

If a page exists both as Markdown and as HTML, the Markdown is used, and ssss says so. Files are read and pages written in UTF-8, or in
the `encoding` in `ssss.yml`. Set `followlinks: false` there to leave out directories that are symbolic links, also from `posts()`.

## Images

Save `photo.jpg` in `site/source/static`, and write this where it shall be shown:

```markdown
![What it shows](/static/photo.jpg)
```

To let a page with many images open faster, add this to `ssss.yml`:

```yaml
images:
  lazy: yes
  sizes: yes
```

**`lazy` lets images wait until they are seen.** All but the first one on a page are loaded when the reader comes near them. The first one is loaded at once, since it is often
seen when the page opens.

**`sizes` makes smaller copies,** so that a phone doesn't load a photo that is made for a large screen. The browser chooses. It counts with an image that is as wide as
the window, or as the image itself if that is less.

- It needs one more library. Install `ssss[images]` instead of `ssss`, or run `uvx 'ssss[images]'`.
- The copies are 480, 960 and 1600 pixels wide. Choose others with `sizes: [400, 800]`. An image is never made larger than it is.
- Copies are made of JPEG, PNG and WebP files, but not of animated ones. They are written in `/resized/`, and don't tell where a photo was taken or anything else that the camera wrote. The photo itself is published as it is.
- The first build takes longer. After that the copies are kept in `~/.cache/ssss`, and those that haven't been used for 90 days are removed. On a build server, keep that directory
  between builds if it takes too long.

This is true for both:

- **The page doesn't jump** when an image comes, since it says how large each one is. That works for PNG, JPEG, GIF and WebP
  files in your site, except for a PNG or WebP that is turned when it is shown.
- **Only images written in Markdown are changed,** not those that you have written as HTML, and not those in layouts.

If you have a stylesheet of your own instead of the one from ssss, add this to it. Otherwise large photos are wider than the page:

```css
img[data-full-size] { max-width: 100%; height: auto; }
```

## Front matter

A page can start with lines about itself. The `---` around them can be left out, but not the empty line after them:

```markdown
---
Title: My Post
Date: 2026-07-29
Description: A short summary.
changefreq: yearly
priority: 0.7
---

Text in **Markdown**.
```

| Line | What it does |
|---|---|
| `Title`, `Description` | For the browser's tab, search engines and lists. Without them: those of the site |
| `Date`, `Updated` | When it was published and changed. ssss [can fill them in](dates.md#automatic-dates) |
| `Topics` | [Topics](topics.md) of a post, with commas between |
| `Image`, `Image_alt` and more | [Social media previews](social-media.md) |
| `Breadcrumbs` | `no` leaves out the [breadcrumbs](breadcrumbs.md) of this page, `yes` shows them |
| `changefreq`, `priority` | For the page in `sitemap.xml` |

Lines of your own work too. `Colour: green` is `{{ colour }}` in the page and in its template.

## Variables

A page is rendered through Jinja2 before Markdown, so it can use variables: `Written by {{ author }}.`

| Variable | Comes from | What it is |
|---|---|---|
| `title` | `Title`, or `site.title` | Title of the page |
| `description` | `Description`, or `site.description` | What it is about |
| `date`, `updated` | `Date`, `Updated` | When it was published and changed, see [dates](dates.md) |
| `image` | `Image`, or `site.image` | Preview image, see [social media previews](social-media.md) |
| `site` | `site` in `ssss.yml` | What is said about the whole site, such as `site.title` |

What is under `site` is also there without `site.`, for example `{{ author }}`. A line with the same name in the front matter
replaces it, so use `site.title` where the title of the page would be in the way.

[Templates](templates.md) have these too, and also:

| Variable | What it is |
|---|---|
| `content` | The page as HTML |
| `page_url` | The address of the page on the site, URL-encoded, such as `/blog/my-post.html` |

The address of an `index.md` is its directory: `/blog/`. With [`clean_urls`](settings.md) the others lose their `.html`.

Put code that contains `{{`, `{%` or `{#` between `{% raw %}` and `{% endraw %}`.

## Lists of posts

`posts("blog")` gives the pages in a directory, newest first. The list on the blog's first page is made with it, so new posts show up there by
themselves:

```markdown
{% for post in posts("blog") -%}
- [{{ post.title | markdown_escape }}]({{ post.page_url }}){% if post.date %} — {{ post.date | readable_date }}{% endif %}
{% endfor %}
```

- **Each post has its front matter,** with names in small letters, and `page_url`. There is also `url`, which always ends with `.html`.
- **Without a `Title`,** `title` is the heading of the post, or the name of its file if the text has no heading, uses Jinja2, or has a letter in the
  heading that `encoding` lacks.
- **The order is by `Date`.** ISO (`2026-07-29`, `2026-7-1 10:30+02:00`), RFC 2822 and English month names (`July 29, 2026`) are
  understood. Posts without a date that ssss understands are last.
- **Left out** are `index.md`, names that start with `_` or `.`, and files that don't match `data` in `ssss.yml`.
- **The directory** is counted from `site/source` and must be there. A mistake such as `posts("blgo")`, or a path such as `posts("..")`,
  stops the build with an error instead of giving an empty list.

Use the `markdown_escape` filter for text inside Markdown. Otherwise a title such as `Arrays [part 1]` or `Using *args` breaks the link.
