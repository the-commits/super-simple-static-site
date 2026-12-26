# Contributing to ssss

## Getting Started

```bash
poetry install
poetry build

# Install commit-msg hook (blocks non-Conventional Commits locally)
poetry run pre-commit install --hook-type commit-msg
```

## Rules

1. **One function, one thing.** At most 25 lines and a complexity of 7. Docstrings don't count.
2. **One file, one job.** At most 200 lines. Docstrings don't count here either.
3. **Names explain the code, and docstrings document it.** No other comments, except what tools read, such as the license header and
   `noqa`. See [docstrings](#docstrings).
4. **Write it once.** Look for a function that does it before you write a new one.
5. **Test first.** See the test fail, then make it pass. Everything in `ssss/` is covered, every branch too.
6. **A page has one address**, the same in links, canonical, sitemap and feed.
7. **What people wrote is theirs.** Never empty a directory that ssss didn't build, and ask before overwriting a file.
   In a page, ssss writes only the lines `Date` and `Updated`, and only when the site or the page says yes.
8. **The documentation is true.** Change it together with the code, and try its examples.
9. **Merge only when every check is green.** Only Safari may be missing.
10. **Refactoring changes the code, never the result.** Every site is built exactly as before.
11. **`ssss.yml` is for the whole site, and the only YAML file.** What is about one page is said in the front matter of that
    page, never in `ssss.yml` or in a file beside it.
12. **Tests are not enough: try it yourself.** Run the change on real sites before you merge it: a new one, one from each
    older version that people use, and one with many pages. A site must never lose files, dates or addresses in an update. If
    the update can't do it for them, stop and say what to do.

13. **What makes or changes text in the build is a step.** Run it with `Steps`, so that others can change or watch it, and write it in
    the table in [how ssss works](docs/how-it-works.md#the-steps-of-a-build). A hook never changes what is written in a page.

Rule 5 is also for size: `scripts/build-large-site` builds 10,000 posts with 3 images each, twice, and checks the result, the
time and the memory. Run it before you open a pull request. CI runs it too.

Rules 10 and 12 are also for upgrades: `scripts/compare-versions` builds seven kinds of sites with the last stable version and with
your change, and shows every difference. CI runs it too. A difference that you mean goes in `scripts/compare/intended.txt`: the
name of the file, where `*` stands for anything, and why, such as `*/rss.xml  the newest post is first`. Say it in the
documentation too, for those who upgrade. Remove the lines after the next stable version.

`tests/test_rules.py` and flake8 check rules 1 to 3, the names of the steps in rule 13 and the type hints, and tests of the built sites check rules 6, 7 and 11. The limits of 25 and
200 lines are not for tests.

## Running Tests

```bash
# Full test suite with coverage
poetry run pytest -n auto --cov=ssss

# Single test function
poetry run pytest tests/test_ssss.py::test_ssss_no_args

# Single test method in a TestCase class
poetry run pytest tests/test_fs.py::Fullpath::test_empty_full_path
```

## Test Coverage

**All new code must have 100% test coverage.** PRs that reduce coverage will not be merged.

- Integration tests go in `tests/test_ssss.py` as plain `pytest` functions. Run the `ssss` CLI via `subprocess` and assert on exit codes and stdout.
- Unit tests go in `tests/test_fs.py` (or a new equivalent file) as `unittest.TestCase` classes.
- Every test starts in an empty directory with an empty home of its own, see `tests/conftest.py`. Write there, or in a temporary directory.
- No mocks in new tests. Use subprocess and the real filesystem. Older tests still patch a few functions.

## Linting

```bash
poetry run flake8
```

It must say nothing. The settings are in `.flake8`, and the versions of all tools are in `poetry.lock`. CI uses the same.

## Code Style

### General

- Python 3.11+
- Max line length: **127 characters**
- No auto-formatter (black, isort). Follow PEP 8 manually, consistent with existing code.
- No f-strings. Use `+` for string concatenation:
  ```python
  print("Output directory: " + output_dir)
  ```

### Imports

Order: stdlib → third-party → internal (`ssss.*`). Use parentheses for long imports, one name per line:

```python
from ssss.common.application.variables import (
    application_default_template_file,
    application_default_template_path,
)
```

### Type Hints

In `ssss/`, add return type hints to standalone functions only. Do not annotate class methods.

```python
def find_config() -> str:
def search_config_in_dir(directory) -> str | None:
def application_config_file_extension() -> list[str]:
```

### Naming

| Kind | Convention | Example |
|---|---|---|
| Modules/packages | `snake_case` | `directory.py` |
| Classes | `PascalCase` | `Application`, `SpecialFiles` |
| Functions | `snake_case` | `find_config`, `get_full_path` |
| Default-value helpers | `application_default_` prefix | `application_default_encoding()` |
| Private instance attributes | double underscore | `self.__config` |

### Docstrings

Every module, class and function has one, the private ones too. They are the reference on the documentation site, and
`tests/test_docstrings.py` checks them. We write them in
[Google style](https://google.github.io/styleguide/pyguide.html#38-comments-and-docstrings), without types when the name says enough:

```python
def have_write_permission(dir_path) -> bool:
    """Tell if new files can be made in a directory.

    Args:
        dir_path: The directory.

    Returns:
        True if this user may both open the directory and write in it.
    """
```

- **The first line is a sentence** that says what it does, seen from the one who calls it.
- **Then why,** when the name can't say it: what it protects against, or what goes wrong without it. Not how: the code says that.
- **`Args`, `Returns` or `Yields`, and `Raises`** when there are any. `Raises` also has what comes from the functions it calls, if the caller must
  know. Say what a value may be when that isn't plain, such as `None` or an empty text.
- **An `Example`** for a function that takes and gives plain values. It is run as a test.

The site is made from `README.md`, `docs/` and the docstrings. `poetry run python scripts/build-project-site` builds it in `website/build`,
and stops if a link leads nowhere. The workflow `Documentation site` publishes it for each stable version. It needs *Settings > Pages >
Source: GitHub Actions* to be chosen once.

### Class Design

Prefer functions, and a class only for state that belongs together. Store internal state in double-underscore private attributes.

### Error Handling

Raise built-in exceptions only — no custom exception classes:

```python
raise FileNotFoundError("Config not found: " + path)
raise PermissionError("No write permission: " + directory)
raise NotImplementedError("Must be implemented by subclass.")
```

Lower-level modules raise. Only the top level, in `ssss/__init__.py`, catches errors, prints them and exits:

```python
except (OSError, ValueError) as e:
    _stop(str(e))
```

### `__init__.py` Conventions

Each package exposes a clean public API via explicit re-exports. No blank lines between single-line imports:

```python
from .directory import make_empty
from .directory import have_write_permission
from .file import find_config
```

## Updating Blades CSS

The scaffold ships a copy of [Blades CSS](https://github.com/open-sveti/blades) and its license. Dependabot can't see
copied files, so update both by hand, from the same version:

```bash
version=3.1.6  # the version to update to
scripts/vendor-npm-file --package @sveti/blades --version "$version" \
    --file css/blades.min.css --to ssss/scaffold/shared/static/css/blades.min.css
poetry run scripts/lower-css --in ssss/scaffold/shared/static/css/blades.min.css --out ssss/scaffold/shared/static/css/blades.min.css
scripts/vendor-npm-file --package @sveti/blades --version "$version" \
    --file LICENSE.md --to ssss/scaffold/blades.LICENSE.md
```

`vendor-npm-file` checks the package against the npm registry's sha512. `lower-css` rewrites the stylesheet for the
browsers in `.browserslistrc`, see [Browsers](docs/browsers.md). Add `--dry-run` to write nothing. Run the tests, then look
at a new scaffold in a browser.

`ssss.css` corrects one rule of Blades, about inline code. A test fails when Blades no longer needs it.

## Branches

We work with [Git Flow](https://nvie.com/posts/a-successful-git-branching-model/).

| Branch | What it is for | From | To |
|---|---|---|---|
| `main` | What is released. Every version is tagged here, e.g. `v3.8.0` | | |
| `develop` | What the next release branch starts from: `main`, and new dependencies and documentation | `main` | |
| `release/v3.8.0-beta` | The work on one epic, and the test of it. Its betas are tagged, e.g. `v3.8.0b1` | `develop` | |
| `feature/short-name` | One change in the sprint | `release/v3.8.0-beta` | `release/v3.8.0-beta` |
| `release/v3.8.0` | The release. The workflow makes it, don't push to it | `release/v3.8.0-beta` | `main` |
| `hotfix/short-name` | A fix of a vulnerability or a bug in a released version | `main` | `main` |
| `hotfix/v3.7.1` | The release of a hotfix. The workflow makes it, don't push to it | `main` | `main` |

- **A feature:** one branch for one change, in small letters with hyphens, e.g. `feature/dates-in-the-header`. It is short-lived,
  and deleted when it is merged.
- **An epic** is what one stable version is about, one at a time. It gives the version, by
  [semantic versioning](https://semver.org): `v3.8.0` with a feature, `v3.7.2` with fixes only. Start its release branch with
  `git push origin origin/develop:refs/heads/release/v3.8.0-beta`. While the version before it is still a beta, start from that
  release branch instead, and `git cherry-pick` its fixes to the new one. Never merge the two: the workflow would lose the merge.
- **The plan** is on GitHub: an epic is a [milestone](https://github.com/the-commits/super-simple-static-site/milestones), its work
  is issues, and the sprints are in the [project](https://github.com/users/the-commits/projects/6). To help, choose an issue and say
  so in it. A pull request says `Closes #N`.
- **The order** is always vulnerabilities, then bugs, then features. Vulnerabilities and bugs in a released version are hotfixes.
- **A sprint** is a week of work on the epic: features, and fixes of what isn't released yet. It starts with a plan. What doesn't
  fit waits for the next sprint, or for the next epic.
- **A beta:** when the work is finished, start the workflow `Beta` on the release branch. It checks the version, tags `v3.8.0b1`
  and publishes it to PyPI as a pre-release, which nobody gets without asking for it: `uvx ssss@3.8.0b1`.
- **Two weeks of testing:** the beta runs on [the-commits.com](https://the-commits.com). What is found is fixed in the release
  branch, and `Beta` is started again for `v3.8.0b2`.
- **A stable release:** after the first beta, the workflow keeps a pull request to `main` with the version and changelog. It can
  be merged after the two weeks, when nothing is left to fix or make faster. That tags the version in `main` and publishes it
  to PyPI. Then the next epic starts.
- **A hotfix** never waits for the epic. Merging it to `main` opens a pull request that releases only the hotfix, without what is collected in `develop`.
- **`main` supersedes `develop`:** after each push to `main`, the workflow puts `develop` and the release branch on top of it, so
  that they are `main` and what isn't released yet. Then update your own branch with `git fetch`, and `git rebase` on the
  branch that you started from.

## Pull Requests

Open a pull request to the branch that you started from. Use the pull request template provided. All checklist items must be addressed before requesting review.

## Commit Messages — Conventional Commits

This project uses [commitizen](https://commitizen-tools.github.io/commitizen/) with the Conventional Commits standard. Commit messages drive automatic changelog generation and version bumping — use the correct format.

### Format

```
<type>(<scope>): <subject>
```

`scope` is optional. `subject` is lowercase, no trailing period.

### Types

| Type | When to use | Version bump |
|---|---|---|
| `feat` | New feature | minor |
| `fix` | Bug fix | patch |
| `docs` | Documentation only | none |
| `refactor` | Code restructure, no behaviour change | patch |
| `test` | Adding or fixing tests | none |
| `chore` | Build, deps, tooling | none |
| `perf` | Performance improvement | patch |

Breaking changes — append `!` after the type or add `BREAKING CHANGE:` in the footer — trigger a **major** bump.

### Examples

```
feat(md): support frontmatter variables in content files
fix(fs): handle missing config directory on first run
docs: update README with configuration examples
chore(deps): bump pyyaml to 6.0.2
feat!: rename --init flag to --setup
```

### Tooling

```bash
# Interactive commit prompt (guides you through the format)
poetry run cz commit

# Bump version and update CHANGELOG automatically
poetry run cz bump
```

