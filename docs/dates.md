# Dates

`Date` is when a page was published, and `Updated` when it was changed. Write them in the front matter, with or without a
time of day and an offset:

```markdown
Date: 2026-12-23 23:19+01:00
Updated: 2026-12-24
```

A post shows both. Lists have the latest day first, as it is written, and the latest time first within a day. `Updated` moves
nothing. It is also `lastmod` in the sitemap, where a time needs an offset; without one, only the day is written. In the
feed, a time without an offset is UTC.

## Automatic dates

ssss can fill in both. A new site has this in `ssss.yml`, and an older site can add it:

```yaml
dates:
  published: yes
  updated: yes
```

It is for posts, the pages directly in `site/source/blog/`. A date that you write always wins, and each page can choose:

| In the front matter | What the page gets |
|---|---|
| Nothing | The automatic date, if it is a post and `ssss.yml` says `yes` |
| `Date: yes`, `Updated: yes` | The automatic date, also on other pages and when `ssss.yml` says `no` |
| `Date: no`, `Updated: no` | No date |
| `Date: 2026-12-23` | That date |

- **Published** is when ssss built the page the first time. Name a draft `_my-post.md`, and it isn't built until you remove
  the `_`.
- **Updated** is when ssss built the page the first time after its text, title or description changed. Templates, topics and
  other front matter don't count, and neither does a change on the day of publishing.

### Commit `ssss.dates.yml`

ssss keeps the automatic dates in `ssss.dates.yml`, beside `ssss.yml`. Commit it together with the pages. **Build before you
commit**: when a site is built somewhere else, for example by a server that publishes it, the dates come from that file. A
page that is missing there becomes new in every such build. ssss says so when it changes the file.

- A page that you rename keeps its dates, as long as you don't change its text at the same time. Build before you give its
  old name to another page.
- A page that you delete is still in the file, so that it has its dates if it comes back. Remove its lines if a new page
  gets the same name.
- To change an automatic date, write one in the page.
- If two branches conflict in the file, keep the lines of both.
- The file is named after the settings: `ssss -c other.yml` uses `other.dates.yml`, with dates of its own. Build with the
  settings that you publish with, and give each site its own.

When you turn this on for an older site, posts without a `Date` are published now. Write a `Date` in them first.

## In templates

Layouts, Markdown and the generated files have the variables `date` and `updated`, and these filters:

| Filter | `2026-12-23 23:19+01:00` | `2026-12-23` | `July 9, 2026` |
|---|---|---|---|
| `readable_date`, for text | `2026-12-23 23:19` | `2026-12-23` | `July 9, 2026` |
| `iso_moment`, for `datetime=""` and meta tags | `2026-12-23T23:19+01:00` | `2026-12-23` | `2026-07-09` |
| `iso_date`, only the day | `2026-12-23` | `2026-12-23` | `2026-07-09` |

A blog made before 3.7.0 has `{{ post.date }}` in its `blog/index.md`, which shows the date as it is written. Change it to
`{{ post.date | readable_date }}` when a post has a time. Automatic dates always do. A site made before 3.6.0 also has a
`blog.j2` of its own, which shows the date the same way and doesn't show `updated`, see
[sites made before 3.6.0](templates.md#sites-made-before-360).
