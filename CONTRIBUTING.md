# Contributing to ssss

## Getting Started

```bash
poetry install
poetry build

# Install commit-msg hook (blocks non-Conventional Commits locally)
poetry run pre-commit install --hook-type commit-msg
```

## Rules

1. **One function, one thing.** At most 25 lines and a complexity of 7.
2. **One file, one job.** At most 200 lines.
3. **Names explain the code.** No comments or docstrings, except what tools read, such as the license header and `noqa`.
4. **Write it once.** Look for a function that does it before you write a new one.
5. **Test first.** See the test fail, then make it pass. Everything in `ssss/` is covered, every branch too.
6. **A page has one address**, the same in links, canonical, sitemap and feed.
7. **What people wrote is theirs.** Never empty a directory that ssss didn't build, and ask before overwriting a file.
8. **The documentation is true.** Change it together with the code, and try its examples.
9. **Merge only when every check is green.** Only Safari may be missing.
10. **Refactoring changes the code, never the result.** Every site is built exactly as before.

Rule 5 is also for size: `scripts/build-large-site` builds 10,000 posts with 3 images each, twice, and checks the result, the
time and the memory. Run it before you open a pull request. CI runs it too.

`tests/test_rules.py` and flake8 check rules 1 to 3 and the type hints, and tests of the built sites check rules 6 and 7. The limits of 25 and
200 lines are not for tests.

## Running Tests

```bash
# Full test suite with coverage
poetry run pytest --cov=ssss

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

Two flake8 passes are required, and both must produce zero errors:

```bash
# Syntax errors and undefined names, everywhere
flake8 . --count --select=E9,F63,F7,F82 --show-source --statistics

# Style and complexity
flake8 ssss scripts/* tests --count --extend-ignore=F401 --max-complexity=7 --max-line-length=127 --statistics
```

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

`ssss.css` corrects one rule of Blades, about inline code. A test fails when Blades no longer needs it, see
[#87](https://github.com/the-commits/super-simple-static-site/issues/87).

## Branches

We work with [Git Flow](https://nvie.com/posts/a-successful-git-branching-model/).

| Branch | What it is for | From | To |
|---|---|---|---|
| `main` | What is released. Every version is tagged here, e.g. `v3.8.0`, and nowhere else | | |
| `develop` | What is ready for the next release | `main` | |
| `beta` | New features, while they are tested on a real site | `develop` | `develop` |
| `feature/short-name` | One change: a feature | `beta` | `beta` |
| `feature/short-name` | One change: a fix that can wait, or documentation | `develop` | `develop` |
| `release/v3.8.0` | The next release. The workflow makes it, don't push to it | `develop` | `main` |
| `hotfix/short-name` | A fix that can't wait for the next release | `main` | `main` |
| `hotfix/v3.7.1` | The release of a hotfix. The workflow makes it, don't push to it | `main` | `main` |

- **A feature:** one branch for one change, in small letters with hyphens, e.g. `feature/dates-in-the-header`. It is short-lived,
  and deleted when it is merged.
- **A beta:** every feature is first merged to `beta`, and tested on [the-commits.com](https://the-commits.com). Try it on your
  site with `uvx --from git+https://github.com/the-commits/super-simple-static-site@beta ssss`. What is found is fixed in
  `beta`. When nothing is left to fix or make faster, `beta` is merged to `develop`.
- **A version a week:** at most one release every seven days. Only hotfixes come in between. Each week starts with putting the
  waiting work in order: urgent bugs, other bugs, then the features that matter most. What doesn't fit waits for the next week.
- **A release:** every push to `develop` opens or updates one pull request to `main`, with the version and changelog that the
  commits ask for. Merging it tags the version in `main` and publishes it to PyPI.
- **A hotfix:** merging it to `main` opens a pull request that releases only the hotfix, without what is collected in `develop`.
- **`main` supersedes `develop`, and `develop` supersedes `beta`:** after each push, the workflow puts the later branch on top
  of the earlier one, so that `develop` is `main` and what isn't released yet, and `beta` is `develop` and what is tested.
  Then update your own branch with `git fetch && git rebase origin/develop`, or `origin/beta`.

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

