# Dates

`Date` is when a page was published, and `Updated` when it was changed. Write them in the front matter, with or without a
time of day and an offset:

```markdown
Date: 2026-12-23 23:19+01:00
Updated: 2026-12-24
```

A post shows both. Lists have the latest day and time first, as they are written: an offset doesn't count. `Updated` moves
nothing. It is also `lastmod` in the sitemap, where a time needs an offset; without one, only the day is written. In the
feed, a time without an offset is UTC.

Each build warns about a date that can't be read, such as `2026-02-30`. Readers see it as it is written, but the post comes last in
lists and has no date in the feed. It also warns about a time that can't be read as it is written, such as `6:00 PM`.

## Automatic dates

ssss can write both lines in the front matter for you. A new site has this in `ssss.yml`, and an older site can add it:

```yaml
dates:
  published: yes
  updated: yes
```

It is for posts, the pages directly in `site/source/blog/`. Each page can choose:

| In the front matter | What ssss does |
|---|---|
| Nothing | Writes the date, if the page is a post and `ssss.yml` says `yes` |
| `Date: yes`, `Updated: yes` | Replaces `yes` with the date, also on other pages and when `ssss.yml` says `no`. A `yes` that was already committed in `Updated` waits until the text changes |
| `Date: no`, `Updated: no` | Nothing. The page doesn't have that date. Write both lines for a page without dates |
| `Date: 2026-12-23` | Nothing. The page has that date |
| `Updated: 2026-12-24` | Keeps the date until the text of the post changes again |

- **`Date`** is written the first time that ssss builds the page. Name a draft `_my-post.md`, and it isn't built until you
  remove the `_`.
- **`Updated`** is written when the text, title or description is another than in the last commit, so it needs git, and
  the page under the same name there, not behind a symlink. The rest of the front matter and the templates don't count, and
  neither does a change on the day of publishing. A date that you write together with the change stays. Without git, ssss
  writes no `Updated`.
- **The next change** gives a post a new `Updated`, once the old one is committed and if `ssss.yml` says `yes`. Otherwise, and
  on other pages, write `Updated: yes` again.

**Build before you commit.** ssss tells which pages it wrote in, and changes nothing else in them. If you forget, a new post
gets its `Date` in the next build. A changed post doesn't get an `Updated`, but ssss warns when the last commit changed the
text of a page without a new one, and says which line to write. It needs the commit before that one: a copy without git, such
as one from `git archive`, can't be checked, and neither can a clone with only one commit, which `actions/checkout` makes
unless you set `fetch-depth: 2`.

**Rename a post in one commit and change its text in the next.** In the same commit it doesn't get an `Updated`, also if you
build first. The build after the commit warns, if the post has the same `Date` as before, and no other page that was added or
removed in that commit has it. A new post that takes over the `Date` of a removed one looks the same, so then ignore the warning.

This pre-commit hook builds for you. It also adds everything else that you have changed in `site/source` to the commit:

```sh
#!/bin/sh
ssss && git add site/source
```

**On a server that builds what you have committed**, use `ssss --read-only`. It shows the same dates but writes nothing in the
pages, so that the next `git pull` works. A post that is committed without a `Date` is new in every such build, and ssss tells
you which. `ssss --strict` does the same, and [fails if a date is missing or forgotten](commands.md#on-a-build-server).

When you move `Date` to a later day, remove `Updated`.

When you turn this on for an older site, posts without a `Date` are published now. Write a `Date` in them first.

### From 3.7.0

ssss 3.7.0 kept these dates in `ssss.dates.yml`, or in `live.dates.yml` when the settings are in `live.yml`. The next build
moves them to the pages if `ssss.yml` says `yes`, and removes the file. The dates stay the same. Only an `Updated` that isn't
later than `Date` is left out, since it was never shown.

1. **Commit what you have changed,** and stop servers that build by themselves, or let them stay on the older version. A plain
   `ssss` there changes the pages, or `ssss.dates.yml`, and the next `git pull` stops. Before that pull, run `git checkout .`
   on the server, which takes back what ssss has changed there.
2. **Build where you write,** with the same `--config` as always. Commit the pages and the removal of the file together.
3. **Upgrade the server,** and use `ssss --read-only` there from now on. If the older version has left an `ssss.dates.yml`
   there, remove it.

```bash
ssss --convert-dates
```

moves the dates without building, also when `ssss.yml` says `no`. Dates of pages that are gone or are drafts stay in the file,
and ssss tells you so. When a date can't be written in a page, it stays in the file and is used from there, and ssss says which
lines to write yourself, first in the page, or second if the first line is `---`. If a page already has another date than the
file, the page decides, and ssss says which date the file had.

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
