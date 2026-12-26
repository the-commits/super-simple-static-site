# Commands

`ssss` builds the site that `ssss.yml` in the same directory describes. It can also be called `ssss.yaml`. If there is none, ssss
looks in `~/.ssss/`. `ssss --help` shows the flags.

| Flag | What it does |
|---|---|
| `--scaffold` | Create config, directories, and starter files, then build |
| `--init` | Create config and directories only |
| `--serve [PORT]` | [Show the site while you write](getting-started.md#look-at-it-while-you-write), at <http://localhost:8000> or another port, without building it |
| `--config`, `-c` | Path to a configuration file |
| `--read-only` | Build without writing [dates](dates.md) in the pages, for a server that builds what others commit |
| `--strict` | Build with `--read-only`, and [fail if there is a warning](#on-a-build-server) |
| `--agent-ready` | (beta) Also write [files for AI agents](agent-ready.md) |
| `--convert-dates` | Move the [dates](dates.md) that ssss 3.7.0 kept in `ssss.dates.yml` to the pages, without building |
| `--customize [FILE]` | Copy one of ssss's [templates](templates.md) to the site, to change it. Without a name: list them |
| `--no-seo` | Omit SEO meta tags ([older sites](templates.md#sites-made-before-360) need a change). With `--scaffold`, also from later builds (`seo: false` in `ssss.yml`) |
| `--no-llm` | Omit `llms.txt` |
| `--no-feed` | Omit the RSS feed |
| `--no-sitemap` | Omit `sitemap.xml` |
| `--version`, `-v` | Print the version and exit |
| `--help`, `-h` | Show help and exit |

With another name or place for the settings: `ssss --config path/to/custom.yml`. Paths in it are still counted from the directory where you
run ssss.

## On a build server

A warning is easy to miss where nobody looks at the build. `ssss --strict` builds the site without writing in the pages, tells everything that needs
a person at once, and ends with a code that stops the publishing:

| Code | What it means |
|---|---|
| 0 | No warnings, and the last commit was checked |
| 1 | There was a warning, or the site couldn't be built |
| 2 | The command line is wrong |
| 3 | No warnings, but nobody can say if an [`Updated`](dates.md) is forgotten. The reason is printed, for example that a page isn't in git or that the clone has only one commit |

In GitHub Actions, get two commits so that they can be compared:

```yaml
steps:
  - uses: actions/checkout@v7
    with:
      fetch-depth: 2
  - run: pipx run ssss --strict
```

Only the last commit is compared with the one before it. If you push several at once, a date that was forgotten in an earlier one isn't seen.
A merge commit is checked as a whole. What counts as a change, and what git can't see, is told in [Dates](dates.md#automatic-dates).

A new post that takes over the `Date` of a removed one looks like a post that was renamed and changed, and gives a warning. Commit
anything else, and it is gone.

If you build without git, let 3 pass and stop on the rest: `ssss --strict || [ $? -eq 3 ]`. The site is built also when there are warnings, so look
at the code before you publish it.

## Files that every build writes

| File | What it is |
|---|---|
| `sitemap.xml` | The pages of the site, with `changefreq` and `priority` for each |
| `rss.xml`, `feed.xml` | The feed of the posts: the pages directly in `blog/`, and others with a `Date`. The two files are the same |
| `llms.txt` | A summary of the site for AI models. It starts with a byte order mark, so that browsers show it as UTF-8 |
| `robots.txt` | Says that everything may be read, and where the sitemap is |

A file of your own with one of these names in `site/source/` is used instead.
