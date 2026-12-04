# Packaging, Linting, and Dual-Host Documentation Modernization

*   **Author:** Tim Swena
*   **Status:** Approved
*   **Date:** 2026-12-03
*   **Document Type:** Living design *(kept in sync with the codebase via same-PR edits and `/egm-drift`; standing version-policy updates also fold into [`python_version_policy.md`](./python_version_policy.md))*
*   **Baseline Commit:** `4d15195` on `main` (`feat: drop Python 3.9 & 3.10 and add support for 3.14 & 3.15` — [PR #99](https://github.com/pydata/pydata-google-auth/pull/99))

--------------------------------------------------------------------------------

## Overview

`pydata-google-auth` is a pure-Python authentication helper library (seven modules under `pydata_google_auth/`, 18 Python files total, no type annotations, currently at version `1.9.1`) published to PyPI. [PR #99](https://github.com/pydata/pydata-google-auth/pull/99) (`4d15195`) established the Python `3.11`–`3.15` support policy and minimum dependency floors, leaving packaging, linter, and documentation tooling upgrades deferred under `NG11` in [`python_version_policy.md`](./python_version_policy.md).

This design addresses those deferred tooling gaps across four areas:

1.  **Declarative PEP 621/639 packaging:** Move package metadata from legacy `setup.py` and `MANIFEST.in` into `pyproject.toml` with static `[project] version`, and replace deprecated direct `setup.py` CLI invocations with PyPA `build` and `twine check --strict`.
2.  **Unified formatting, linting, and contributor setup:** Keep `nox` as the task runner across both `uv` and `virtualenv` environments. Replace `black==22.12.0` and unpinned `flake8` / [`.flake8`](../../.flake8) in a single clean-break PR with pinned `ruff` and optional `.pre-commit-config.yaml` hooks (including Conventional Commits on `commit-msg`), aligned with [`google/bigframes`](https://github.com/google/bigframes) (shared maintainer team), excluding type checking (`pyrefly`) and custom version-sync scripts.
3.  **Single official distribution channel (PyPI):** Remove all `conda` and `conda-forge` references across the repository to satisfy organizational constraints (`NG1`).
4.  **Upgraded Sphinx and dual-host documentation deployment:** Upgrade Sphinx from `4.5.0` to `9.2.0` (aligning all tooling and documentation `nox` sessions onto Python `3.14`) and deploy an unversioned, `noindex` GitHub Pages mirror via a single least-privilege GitHub Actions workflow alongside canonical Read the Docs. Validating GitHub Pages now lets a follow-up design attach and verify a custom domain before changing `WEBAPP_REDIRECT_URI` (`NG2`).

## The Problem

Six operational and maintenance gaps remain after [PR #99](https://github.com/pydata/pydata-google-auth/pull/99):

1.  **Deprecated `setup.py` CLI calls and dynamic metadata:** [`noxfile.py`](../../noxfile.py) (`lint_setup_py`) runs `python setup.py check --restructuredtext --strict`, and [`release-procedure.md`](../../release-procedure.md) runs `python setup.py sdist bdist_wheel`. Both direct `setup.py` CLI invocations are deprecated by PyPA in favor of PEP 517 build frontends (`python -m build`) and `twine check`. `setup.py` also omits `long_description_content_type` (triggering a `twine check` warning), uses generic `license="BSD License"` instead of SPDX `BSD-3-Clause` matching [`LICENSE.txt`](../../LICENSE.txt), and forces periodic minimum-dependency CVE audits (`uv pip compile --resolution=lowest --no-build`) to rely on a pre-generated `pydata_google_auth.egg-info/requires.txt` file because dynamic `setup.py` cannot be parsed without invoking a build.
2.  **Release-procedure hazards:** [`release-procedure.md`](../../release-procedure.md) tags and pushes all local tags (`git push upstream main --tags`) *before* building or verifying distributions, runs `git clean -xfd` (which deletes all untracked and gitignored files, including `.venv/` and `.nox/`), omits `twine check --strict dist/*`, and verifies TestPyPI uploads using `--extra-index-url https://pypi.org/simple` (exposing the maintainer workstation to dependency confusion if a higher-version transitive package is squatted on `test.pypi.org`). Building verification archives into `./dist/` also risks uploading stale files.
3.  **Outdated, fragmented linting and cross-project drift:** [`noxfile.py`](../../noxfile.py) pins `black==22.12.0` (which shares Python dependencies such as `click` and `packaging` with [`google-cloud-testutils`](https://github.com/googleapis/google-cloud-python/tree/main/packages/google-cloud-testutils), the package providing the `lower-bound-checker` CLI that verifies installed dependency lower bounds against `testing/constraints-3.11.txt`) alongside unpinned `flake8` and [`.flake8`](../../.flake8). Sibling projects such as [`google/bigframes`](https://github.com/google/bigframes) use pinned `ruff` (with import sorting and `nox -s format`) and `.pre-commit-config.yaml`. Contributors switching between repos hit divergent commands, formatting rules, and hook conventions.
4.  **`uv` incompatibility in `nox` and stale contributor docs:** In [`noxfile.py`](../../noxfile.py), `default()` (the shared helper invoked by `unit`) and `system()` call `python -m pip list` and `python -m pip check`, which fail with `ModuleNotFoundError: No module named 'pip'` inside unseeded `uv` virtual environments. [`.gitignore`](../../.gitignore) omits `.venv/`, `venv/`, and `.ruff_cache/`; [`docs/README.rst`](../README.rst) gives a wrong directory name (`cd pydata-google-docs/docs/source`); and [`docs/source/contributing.rst`](../source/contributing.rst) directs contributors to bare `nox` (which fails unless all five Python versions `3.11`–`3.15` are installed) and outdated CircleCI instructions. *(Existing CI status: [`.circleci/config.yml`](../../.circleci/config.yml) is legacy and non-blocking per `NG1` in [`python_version_policy.md`](./python_version_policy.md); unit and lint checks currently run locally.)*
5.  **Unmaintained `conda`/`conda-forge` references:** Seven repository files document `conda` installs, `conda` developer environments, or post-release `conda-forge/pydata-google-auth-feedstock` mirroring (listing `conda` ahead of `pip` in [`README.rst`](../../README.rst) and [`docs/source/install.rst`](../source/install.rst)). Organizational constraints prohibit the maintainer team from engaging with `conda` or updating external `conda-forge` feedstocks, so documenting `conda-forge` as an official channel or release step misrepresents team ownership.
6.  **Legacy Sphinx (`4.5.0`) and single-host OAuth redirect readiness:** [`docs/requirements-docs.txt`](../requirements-docs.txt) pins `sphinx==4.5.0` and five `sphinxcontrib-*` compatibility pins (`1.0.2`–`2.0.1`, for Sphinx `4.x`), citing `googleapis/sphinx-docfx-yaml` (a DocFX YAML extension that [`docs/source/conf.py`](../source/conf.py) does not load). Sphinx `4.5.0` fails on Python `3.13+` (`imghdr` removal). [`docs/source/conf.py`](../source/conf.py) hardcodes `version = "0.1.0"`, `release = "0.1.0"`, and a `2017` copyright, uses legacy `intersphinx_mapping` / `extlinks` schemas that break on Sphinx `9.x` under `-W`, loads a deprecated `css_files` override in [`docs/source/_templates/layout.html`](../source/_templates/layout.html), and references a missing `theme.css` (HTTP 404 on every page) in [`docs/source/_static/style.css`](../source/_static/style.css). Separately, Read the Docs serves the live OAuth2 redirect URI hardcoded in [`pydata_google_auth/auth.py`](../../pydata_google_auth/auth.py) (`WEBAPP_REDIRECT_URI = "https://pydata-google-auth.readthedocs.io/en/latest/oauth.html"`) and the site-verification meta tag in [`docs/source/index.rst`](../source/index.rst). Validating GitHub Pages deployment alongside Read the Docs now—without breaking `oauth.html` or polluting search indexing—prepares for attaching and verifying a custom domain before any `WEBAPP_REDIRECT_URI` change.

## Goals

*   **G1 — Declarative PEP 621/639 packaging:** Replace `setup.py` and `MANIFEST.in` with `pyproject.toml` using `setuptools`, static `[project] version`, `text/x-rst` readme metadata, SPDX `BSD-3-Clause` licensing, canonical lowercase dependency entries preserving CVE-override comments, and explicit flat-layout package discovery excluding `tests/`.
*   **G2 — Standardized build and release verification:** Use PyPA `build` into a clean temporary directory (`nox -s lint_packaging`), `twine check --strict`, and minimal archive invariant checks verifying `LICENSE.txt` and `README.rst` are included while `docs/`, `tests/`, and `testing/` are excluded. Harden [`release-procedure.md`](../../release-procedure.md) to verify a clean git worktree, test on TestPyPI without `--extra-index-url` dependency confusion, tag only after verification, and replace `git clean -xfd` and `--tags` wildcard pushes.
*   **G3 — Zero-build CVE audit and version parity:** Enable `uv pip compile --resolution=lowest --no-build pyproject.toml` to read static `[project] dependencies` and `[project] version` directly without `egg-info/requires.txt`, and verify parity between `pyproject.toml` and [`pydata_google_auth/version.py`](../../pydata_google_auth/version.py) inside `nox -s lint` until `release-please` (`NG5`) lands.
*   **G4 — Backend-neutral `nox` and unified tooling Python:** Support both unseeded `uv` virtual environments and standard `virtualenv` + `pip` in `nox`. Align all tooling and documentation sessions (`lint`, `format`, `lint_packaging`, `cover`, and `docs`) onto Python `3.14` so contributors need a single interpreter (`3.14`) to run all tooling and `unit-3.14`, while keeping `.venv/`, `venv/`, and `.ruff_cache/` ignored.
*   **G5 — Clean-break `ruff` and `pre-commit` migration:** Replace `black==22.12.0` and `flake8` / [`.flake8`](../../.flake8) in one PR with pinned `ruff` configured in `pyproject.toml` matching [`google/bigframes`](https://github.com/google/bigframes) (`select = ["I", "F"]`), exposing `nox -s lint` and `nox -s format`, and adding `.pre-commit-config.yaml` with `ruff-check`, `ruff-format`, and `conventional-pre-commit` (`commit-msg`). Maintain `ruff`'s version with two explicit literals (`noxfile.py` and `.pre-commit-config.yaml`), with no custom sync script or YAML parser.
*   **G6 — Complete removal of `conda`/`conda-forge` references:** Remove all `conda` and `conda-forge` references across the seven repository files (`NG1`), fix adjacent broken documentation text, and state explicitly in [`README.rst`](../../README.rst) and [`docs/source/install.rst`](../source/install.rst) that PyPI is the sole official distribution channel.
*   **G7 — Isolated Sphinx `9.2.0` upgrade on Python `3.14`:** Drop unused `sphinx-docfx-yaml` compatibility pins, upgrade Sphinx to `9.2.0` on Python `3.14` across `nox -s docs` and [`.readthedocs.yml`](../../.readthedocs.yml) while keeping the docs build hash-pinned (regenerating `docs/requirements-docs.lock`), repair legacy `conf.py`/template/CSS defects, mark `oauth.rst` `noindex, nofollow`, and keep this upgrade isolated from dual-host changes so live `oauth.html` retains single-commit rollback.
*   **G8 — Least-privilege dual-host documentation deployment:** Deploy an unversioned, `noindex` GitHub Pages mirror (including `oauth.html` with `noindex, nofollow`, canonical links pointing to Read the Docs, and no `google-site-verification` tag) via a single split-job `.github/workflows/docs.yml` workflow, preserving Read the Docs as canonical host and keeping `pydata.github.io` unregistered as an OAuth redirect URI until a custom domain is configured and verified (`NG2`). Keep [`python_version_policy.md`](./python_version_policy.md) current in the same PRs and index designs in `docs/designs/README.md` (`NG9` in `python_version_policy.md`).

## Non-Goals

*   **NG1 — Engaging with external `conda-forge` repositories:** Modifying, handing off, opening PRs against, or archiving `conda-forge/pydata-google-auth-feedstock` is prohibited by organizational constraints on the maintainer team (see [Risks & Mitigations](#risks--mitigations)).
*   **NG2 — Custom domain setup and `WEBAPP_REDIRECT_URI` migration:** Configuring DNS for a dedicated custom domain on GitHub Pages, verifying it live, and only then changing `WEBAPP_REDIRECT_URI` away from `https://pydata-google-auth.readthedocs.io/en/latest/oauth.html` are deferred to a separate design.
*   **NG3 — Versioned docs on GitHub Pages:** GitHub Pages hosts unversioned HTML built from `main` only; Read the Docs retains versioned docs (`stable` and `latest`).
*   **NG4 — General unit/lint CI migration off CircleCI:** Replacing legacy, non-blocking [`.circleci/config.yml`](../../.circleci/config.yml) unit and lint jobs remains tracked as `NG1` in [`python_version_policy.md`](./python_version_policy.md). Only the new GitHub Pages docs workflow lives under `.github/workflows/`.
*   **NG5 — Release automation (`release-please`) and PyPI Trusted Publishing:** Automating version bumps, changelog generation, and OIDC PyPI uploads remains deferred (`NG2` in [`python_version_policy.md`](./python_version_policy.md)).
*   **NG6 — Static type checking (`pyrefly`) or type annotations:** `pydata_google_auth/` has no type annotations today; adding the `pyrefly` type checker or annotating modules is out of scope.
*   **NG7 — Custom pre-commit version-sync script or YAML parser:** Replicating `google/bigframes`'s `scripts/sync_pre_commit.py` or scraping `.pre-commit-config.yaml` with regex in `noxfile.py` is excluded; two explicit version literals are simpler for a single tool pin.
*   **NG8 — Dynamic PEP 621 versioning (`dynamic = ["version"]`):** Excluded in favor of static `[project] version` in `pyproject.toml`.
*   **NG9 — Public API removals, CLI script entry points, `oauth.html` runtime hardening, and release sequencing:** Removing deprecated `auth_local_webserver` (superseded by `use_local_webserver`), adding `[project.scripts]` (`__main__.py` invokes `parse_args()` at module top level), runtime hardening of `oauth.html` (see [Future Improvements](#future-improvements)), and release ordering relative to the next feature release are excluded.

## Open Questions

None.

## Critical User Journeys (CUJs)

### CUJ 1: Maintainer Verifying and Publishing a Release Package

*   **Given:** A maintainer has bumped the version string in both `pyproject.toml` and [`pydata_google_auth/version.py`](../../pydata_google_auth/version.py) on a clean checkout (`setup.py` and `MANIFEST.in` deleted).
*   **When:** The maintainer runs `nox -s lint` and `nox -s lint_packaging`, checks `git status --porcelain` is empty, builds distributions with `python -m build`, runs `twine check --strict dist/*`, tests the package from TestPyPI via the two-step isolated venv install, tags and pushes `git push upstream main x.x.x`, and uploads to PyPI.
*   **Then:** `nox -s lint` verifies version equality between `pyproject.toml` and `version.py` plus lower-bound parity against `testing/constraints-3.11.txt`; `nox -s lint_packaging` builds into a clean temporary directory (leaving `./dist/` untouched), passes `twine check --strict` with no warnings, and verifies archive invariants. The documented cleanup command deletes only `dist`, `build`, and `*.egg-info`, leaving `.venv/` and `.nox/` intact, and the Git tag is pushed only after distributions pass verification.

### CUJ 2: Maintainer Running a Periodic Minimum-Dependency CVE Audit

*   **Given:** A maintainer has `uv`/`uvx` and network access locally and wants to audit lowest-version runtime dependencies on `<min>` (`3.11`) and `<max>` (`3.15`) Python without compiling source distributions.
*   **When:** The maintainer runs `uv pip compile --resolution=lowest --no-build --python-version <ver> pyproject.toml -o <temp-dir>/lowest-<ver>.txt` followed by `uvx pip-audit --no-deps --disable-pip --strict --aliases --desc -r <temp-dir>/lowest-<ver>.txt`.
*   **Then:** `uv` reads static `[project] dependencies` and `[project] version` directly from `pyproject.toml` without invoking a build backend or requiring `pydata_google_auth.egg-info/requires.txt`, and `pip-audit` audits the compiled lockfile without build errors.

### CUJ 3: External Contributor Setting Up, Formatting, and Testing Locally

*   **Given:** A contributor clones `pydata-google-auth` with either `uv` or standard `virtualenv`/`pip` installed, and Python `3.14` (the single interpreter used by all tooling and docs sessions once `PR 4` merges; Python `3.11` is additionally needed only for `unit-3.11` minimum-dependency runtime tests).
*   **When:** The contributor follows the Quickstart in [`docs/source/contributing.rst`](../source/contributing.rst), optionally installs hooks with `pre-commit install`, runs `nox -s format`, commits a change, and runs `nox -s lint`, `nox -s lint_packaging`, `nox -s unit-3.14`, and `nox -s docs`.
*   **Then:** `pre-commit install` activates both `pre-commit` (`ruff-check`, `ruff-format`) and `commit-msg` (`conventional-pre-commit`) hooks; `pre-commit` and `nox` run the same pinned `ruff` version and `[tool.ruff]` rules from `pyproject.toml` without conflicting reformatting edits; and `nox -s unit-3.14` logs installed packages and validates dependency integrity under both unseeded `uv` and `virtualenv`. Local `.venv/`, `venv/`, and `.ruff_cache/` remain untracked via [`.gitignore`](../../.gitignore).

### CUJ 4: Maintainer Merging Code or Documentation Changes with Dual-Host Docs Deployment

*   **Given:** A PR edits docstrings under `pydata_google_auth/` or documentation under `docs/source/`, and GitHub repository settings configure Pages with `Source: GitHub Actions` restricted to `main`.
*   **When:** The PR is opened and merged to `main`.
*   **Then:** On the PR, `.github/workflows/docs.yml` runs the read-only `build` job (`DOCS_TARGET=ghpages nox -s docs`, `sphinx-build -W`, plus post-build assertions) while Read the Docs builds its PR preview (`DOCS_TARGET=readthedocs`). After merge to `main`, Read the Docs rebuilds canonical versioned docs on Python `3.14` (preserving `en/latest/oauth.html` and its `google-site-verification` tag), and `.github/workflows/docs.yml` deploys unversioned `noindex` HTML (including `oauth.html` with `noindex, nofollow` and no `google-site-verification` tag) to `https://pydata.github.io/pydata-google-auth/` from an isolated `deploy` job.

### CUJ 5: End User Installing the Library and Reading Documentation

*   **Given:** A user visits PyPI, GitHub [`README.rst`](../../README.rst), Read the Docs, or the GitHub Pages mirror.
*   **When:** The user checks installation instructions, reads release notes (`:issue:` links), or invokes `get_user_credentials(use_local_webserver=False)`.
*   **Then:** Installation docs state that PyPI (`pip install pydata-google-auth`) is the sole official distribution channel (no `conda`/`conda-forge` references remain); rendered docs display the package version rather than `0.1.0`, issue links render with numbers (`GH#99`), pages load without `theme.css` 404s, search engines receive Read the Docs as canonical, and manual browser OAuth redirects continue operating via Read the Docs `en/latest/oauth.html`.

## Technical Plan (Architecture)

The target architecture consolidates package metadata, runtime dependencies, flat-layout package discovery, and `ruff` configuration inside `pyproject.toml`; keeps `nox` as a thin, backend-neutral task runner (`uv|virtualenv`) with all tooling and docs sessions aligned on Python `3.14` (once `PR 4` unlocks Sphinx `9.2.0`); keeps `ruff`'s version in two explicit literals (`noxfile.py` and `.pre-commit-config.yaml`); and deploys one Sphinx `9.2.0` documentation tree to Read the Docs (canonical) and GitHub Pages (unindexed staging mirror) via one split-job workflow. Exact version pins, commit SHAs, and baseline line targets are consolidated in the [Detailed Implementation Plan](#detailed-implementation-plan).

```mermaid
flowchart LR
    PyProject["pyproject.toml (PEP 621/639, tool.ruff)"] --> Build["PyPA build (setuptools)"]
    PyProject --> UV["uv pip compile --no-build"]
    PyProject --> NoxLint["nox -s lint / format (Python 3.14)"]
    VersionPy["version.py"] -->|"ast parity"| NoxLint
    Constraints["constraints-3.11.txt"] --> NoxLint
    Constraints --> NoxUnit["nox -s unit-3.11..3.15"]
    PreCommit[".pre-commit-config.yaml (optional hooks)"] --> LocalHooks["ruff + commit-msg"]
    Build --> DistCheck["nox -s lint_packaging (Python 3.14)"]
    Build --> PyPI["PyPI (sole official channel)"]
    DocsSrc["docs/source/ + docstrings"] --> Sphinx["nox -s docs (Python 3.14, Sphinx 9.2)"]
    DocsSrc --> RTD["Read the Docs (canonical, oauth.html)"]
    Sphinx -->|"build job (contents: read)"| GHA[".github/workflows/docs.yml"]
    GHA -->|"main-only deploy (pages: write)"| GHPages["GitHub Pages (noindex mirror)"]
```

*   **Design index (`docs/designs/README.md`):** Created in `PR 0` as the single entry point for repository design documents (`NG9` in [`python_version_policy.md`](./python_version_policy.md)), referenced from [`CONTRIBUTING.md`](../../CONTRIBUTING.md) and [`docs/source/contributing.rst`](../source/contributing.rst).

### 1. Declarative PEP 621/639 Packaging (`pyproject.toml`)

*   **Build frontend and backend:** Use PyPA `build` (PyPI package **`build`**, invoked via `python -m build` or `pyproject-build`—never `pip install pyproject-build`) with `[build-system]` requiring `setuptools` (`setuptools.build_meta`) at a version supporting PEP 639 (`license` string + `license-files`).

#### Metadata Mapping (`setup.py` / `MANIFEST.in` → `pyproject.toml`)

| Field / Section | Legacy `setup.py` / `MANIFEST.in` | Target `pyproject.toml` Schema | Compatibility Delta |
| :--- | :--- | :--- | :--- |
| `name` | `NAME = "pydata-google-auth"` | `name = "pydata-google-auth"` | Sdist filename normalizes to `pydata_google_auth-<ver>.tar.gz` under PEP 625. |
| `version` | `exec()` on `version.py` | Static `version = "1.9.1"` | Mirrors [`version.py`](../../pydata_google_auth/version.py); verified equal in `nox -s lint`. |
| `description` | String literal | `"PyData helpers for authenticating to Google APIs"` | Unchanged. |
| `readme` | `long_description=readme()` | `{file = "README.rst", content-type = "text/x-rst"}` | Emits `Description-Content-Type: text/x-rst`, fixing the `twine check` warning. |
| `requires-python` | `python_requires=">=3.11"` | `requires-python = ">=3.11"` | Read by `ruff` to infer `target-version = "py311"`. |
| `license` / `license-files` | `license="BSD License"` + Trove classifier | `license = "BSD-3-Clause"`, `license-files = ["LICENSE.txt"]` | Removes `"License :: OSI Approved :: BSD License"` classifier (`setuptools>=77` rejects combining it with SPDX). Emits Core Metadata `2.4` (requires `twine>=6.1.0`). |
| `authors` | `author`, `author_email` | `[{name = "The PyData Development Team", email = "pydata@googlegroups.com"}]` | Emits RFC 5322 `Author-email:` header. |
| `keywords` | `keywords="data"` | `keywords = ["data"]` | Converted to PEP 621 string array. |
| `classifiers` | Python `3.11`–`3.15` + BSD classifier | Retain all classifiers except the BSD license classifier | Aligned with `UNIT_TEST_PYTHON_VERSIONS` in `noxfile.py`. |
| `urls` | `url="https://github.com/pydata/pydata-google-auth"` | `[project.urls]` (`Homepage`, `Repository`, `Documentation`, `Changelog`) | Full URLs listed in `PR 1` Item 6; `Documentation` stays on Read the Docs until `NG2`. |
| `dependencies` | `INSTALL_REQUIRES` (3 direct + 6 CVE overrides) | Static `[project] dependencies = [...]` | Preserves all 9 lowercase hyphenated strings plus `# Policy:` and `# Parent / Advisories / Removal trigger` comments verbatim for CVE traceability. |
| `scripts` | None | Omitted | [`__main__.py`](../../pydata_google_auth/__main__.py) executes `parser.parse_args()` at module top level; CLI stays `python -m pydata_google_auth`. |
| `packages.find` | `find_packages(exclude=["contrib", "docs", "tests*"])` | `[tool.setuptools.packages.find]` `include = ["pydata_google_auth*"]` | Prevents flat-layout auto-discovery from packing `tests/` (which contains `__init__.py`), `testing/`, or `docs/`. |

*   **Version parity check (until `release-please` `NG5` lands):** Keeping static `[project] version` enables zero-build reads by `uv pip compile --resolution=lowest --no-build pyproject.toml`, while keeping static `__version__` in [`pydata_google_auth/version.py`](../../pydata_google_auth/version.py) preserves uninstalled-checkout imports. `nox -s lint` compares `[project]["version"]` (via stdlib `tomllib`) against `__version__` in `pydata_google_auth/version.py` parsed via `ast.parse` + `ast.literal_eval` (no `exec()` and no `import pydata_google_auth.version`, which would trigger `__init__.py` → `.auth` → `google_auth_oauthlib` and fail inside `--no-deps` venvs). Execute this check inside the session's Python interpreter (`session.run("python", "-c", ...)`) so host `nox` installed on Python `3.10` never fails importing `tomllib`.
*   **Deleting `MANIFEST.in` without heavy imperative duplication:** Isolated `setuptools` (with no `setuptools-scm`) packs only `pyproject.toml`, `README.rst`, `LICENSE.txt` (via `license-files`), `PKG-INFO`, and `.py` files under `pydata_google_auth/`. Rather than re-implementing all eight `MANIFEST.in` `global-exclude` rules (e.g., `*.pyc`, `.DS_Store`, `*.png`, `*~`, `*.so`, `*.pyd`, `#*`, `.git*`) or hardcoding every internal `.py` filename inside `noxfile.py`, `nox -s lint_packaging` performs `twine check --strict` plus a minimal invariant check on a fresh temporary build directory: exactly 1 `.tar.gz` and 1 `.whl` produced; sdist contains `pyproject.toml`, `README.rst`, `LICENSE.txt`, and `pydata_google_auth/*.py`; wheel contains `pydata_google_auth/*.py` and `*.dist-info/licenses/LICENSE.txt`; neither archive contains `docs/`, `tests/`, `testing/`, `__pycache__/`, or `*.pyc`. Preventing untracked `.py` leaks is enforced at the root cause via `git status --porcelain` in [`release-procedure.md`](../../release-procedure.md).
*   **Zero-build CVE audit and editable installs:** Replace `pydata_google_auth.egg-info/requires.txt` in [`python_version_policy.md`](./python_version_policy.md) with `pyproject.toml`. In `nox -s lint`, `session.install("--no-deps", "-e", ".")` switches to PEP 660 editable mode; `google-cloud-testutils` (`lower-bound-checker`) reads installed `.dist-info/METADATA` via `importlib.metadata`, independent of `setup.py` (standalone `#` comment restrictions apply only to `testing/constraints-3.11.txt`, not `pyproject.toml`). Correct the note in `python_version_policy.md` that implied `pyproject.toml` removes PEP 517 build isolation—`[build-system]` requires it.
*   **Release procedure safety fixes ([`release-procedure.md`](../../release-procedure.md)):**
    *   Bump version in both `pyproject.toml` and `pydata_google_auth/version.py` (checked by `nox -s lint`).
    *   Require an empty `git status --porcelain` before building.
    *   Replace `git clean -xfd` (which deletes all untracked and gitignored files, including `.venv/` and `.nox/`) with `rm -rf dist build *.egg-info`.
    *   Replace `python setup.py sdist bdist_wheel` with `python -m build` and run `twine check --strict dist/*`.
    *   Replace the TestPyPI `--extra-index-url` install command with a two-step isolated venv install (install runtime dependencies from `https://pypi.org/simple` first, then `pydata-google-auth==x.x.x` from `https://test.pypi.org/simple/` with `--no-deps`) to eliminate TestPyPI dependency confusion.
    *   Move `git tag -a x.x.x -m 'Version x.x.x'` and `git push upstream main x.x.x` (replacing `--tags`) *after* build, `twine check --strict`, and TestPyPI verification succeed, right before the final PyPI upload.

### 2. Backend-Neutral `nox` Sessions and `uv` Developer Workflow

*   **`uv` with `virtualenv` fallback:** Set `nox.needs_version = ">=2024.3.2"` and `nox.options.default_venv_backend = "uv|virtualenv"`. When `uv` is on `PATH`, `nox` creates unseeded virtual environments; when `uv` is absent, `nox` falls back to `virtualenv` + `pip`. Note in contributor docs that modern `nox` + `uv` defaults (`download_python = "auto"`) may automatically download missing CPython interpreters unless disabled (`NOX_DOWNLOAD_PYTHON=never` / `UV_PYTHON_DOWNLOADS=never` in offline environments).
*   **Shared environment-inspection helper:** Extract the duplicate `pip list` / `pip check` calls in `default()` (helper invoked by `unit`) and `system()` (live-credential integration test session) into `_log_and_check_env(session)`:
    *   When `session.venv_backend == "uv"`: run `uv pip list --python <session.virtualenv.location>` and `uv pip check --python <session.virtualenv.location>` (`external=True`; passing `session.virtualenv.location` is cross-platform on Windows/POSIX and avoids override by an inherited `UV_PYTHON`).
    *   Otherwise: run `python -m pip list` and `python -m pip check`.
*   **Packaging session (`lint_setup_py` → `lint_packaging`):** Legacy `.circleci/config.yml` invokes only `unit-3.XX cover` and `lint`. Rename `lint_setup_py` to `lint_packaging` (kept in `nox.options.sessions`), install `build>=1.2.0` and `twine>=6.1.0`, pass `--installer uv` to `python -m build` when `session.venv_backend == "uv"` (avoiding `ensurepip` failures on minimal Linux distros), build into a freshly cleared subdirectory of `session.create_tmp()` (safe under `nox -r`), expand archive paths in Python, run `twine check --strict`, and run the minimal `tarfile`/`zipfile` invariant check from [§1](#1-declarative-pep-621639-packaging-pyprojecttoml).
*   **Unified tooling Python (`TOOL_PYTHON_VERSION = "3.14"`):** Keep `DEFAULT_PYTHON_VERSION = _SORTED_PYTHON_VERSIONS[0]` (`"3.11"`) for minimum-dependency floor derivation (`constraints-{DEFAULT_PYTHON_VERSION}.txt`). Through `PR 3`, all tooling and docs sessions remain on `DEFAULT_PYTHON_VERSION` (`"3.11"`) because `sphinx==4.5.0` breaks on Python `3.13+`. In **`PR 4`** (once Sphinx upgrades to `9.2.0`), add `TOOL_PYTHON_VERSION = "3.14"`, invert `lint()`'s constraints path lookup from `constraints-{session.python}.txt` to `constraints-{DEFAULT_PYTHON_VERSION}.txt`, and bind all five tooling/docs sessions (`lint`, `format`, `lint_packaging`, `cover`, and `docs`) to `TOOL_PYTHON_VERSION = "3.14"` (`google-cloud-testutils` `1.10.1` declares Python `3.10`–`3.15` support). That keeps every commit on `main` runnable with **one** single interpreter for all tooling and docs (`3.11` before `PR 4`, `3.14` from `PR 4` onward).
*   **Contributor docs and `.gitignore`:** Ignore `.venv/`, `venv/`, and `.ruff_cache/`. Update [`docs/source/contributing.rst`](../source/contributing.rst) with a short Quickstart, a tool-roles table (`uv`, `nox`, `pre-commit`, `ruff`), targeted single-interpreter `nox` commands (avoiding bare `nox` under `error_on_missing_interpreters = True`), `uv venv` + `uv pip install -e .` alongside `python -m venv`, and updated references reflecting that legacy CircleCI is inactive.

### 3. Unified Linting, Formatting, and `pre-commit` (`ruff`)

*   **Centralized configuration in `pyproject.toml`:** Delete [`.flake8`](../../.flake8) and configure `ruff` under nested tables matching [`google/bigframes`](https://github.com/google/bigframes):
    *   `[tool.ruff]`: `line-length = 88` (omit `target-version` so Ruff derives `"py311"` from `[project] requires-python = ">=3.11"`).
    *   `[tool.ruff.lint]`: `select = ["I", "F"]` (matches `google/bigframes` verbatim; trade-off regarding dropped legacy `E`/`W` rules documented in [Alternative 6](#alternative-6-stricter-or-minimal-ruff-rules-extend-select--i-or-e-f-i-w) and [Risks & Mitigations](#risks--mitigations)).
    *   `[tool.ruff.lint.isort]`: `known-first-party = ["pydata_google_auth"]`.
*   **No CLI rule overrides and unified paths:** Define `LINT_PATHS = ["docs", "pydata_google_auth", "tests", "noxfile.py"]`. Neither `nox` nor `.pre-commit-config.yaml` duplicates `--select`, `--line-length`, or `--target-version` CLI flags. Remove unused `import os` and `import sys` from [`docs/source/conf.py`](../source/conf.py) (`F401`), and verify whether `import google.oauth2.credentials` in [`pydata_google_auth/auth.py`](../../pydata_google_auth/auth.py) is flagged by `F401` under `ruff==0.17.6`.
*   **Two explicit `ruff` version literals (no sync script or YAML parser):** Declare `RUFF_VERSION` explicitly in [`noxfile.py`](../../noxfile.py) (matching the existing `BLACK_VERSION` convention) and pin `astral-sh/ruff-pre-commit` explicitly by commit SHA in `.pre-commit-config.yaml`. Keeping two explicit literals avoids import-time coupling between mandatory `nox` sessions and the optional `.pre-commit-config.yaml`, avoids regex-on-YAML fragility (`pre-commit autoupdate --freeze`, quotes, key ordering), and requires zero sync code.
*   **Dependency conflict removal:** Replacing `black==22.12.0` and `flake8` with the standalone `ruff` Rust binary removes the `click`/`packaging` overlap with `google-cloud-testutils` inside `nox -s lint`.
*   **`.pre-commit-config.yaml` hooks:**
    *   Declare `default_install_hook_types: [pre-commit, commit-msg]` and `default_stages: [pre-commit]` so a single `pre-commit install` enables both hook stages (otherwise `commit-msg` is skipped).
    *   `astral-sh/ruff-pre-commit` (SHA-pinned): `- id: ruff-check` (`args: [--fix]`, not deprecated `ruff`) and `- id: ruff-format`, scoped to `LINT_PATHS`.
    *   `compilerla/conventional-pre-commit` (SHA-pinned): `- id: conventional-pre-commit` with `stages: [commit-msg]` and default types (adding `ci`, `refactor`, `style`, and `revert` to the seven types already listed in [`docs/source/contributing.rst`](../source/contributing.rst)).
*   **`nox` session contract:**
    *   `nox -s lint`: installs `RUFF_VERSION` and `google-cloud-testutils>=1.7.1`, calls `session.install("--no-deps", "-e", ".")`, runs `ruff check` and `ruff format --check` on `LINT_PATHS`, runs the `tomllib` + `ast` version parity check, and runs `lower-bound-checker check` against `testing/constraints-3.11.txt`.
    *   `nox -s format` (replaces `blacken`; excluded from `nox.options.sessions`): installs only `RUFF_VERSION`, runs `ruff check --fix` before `ruff format` on `LINT_PATHS`.
*   **Single clean-break migration (`PR 2`):** Apply the `ruff` config switch, `.flake8` deletion, `.pre-commit-config.yaml` addition, `noxfile.py` update, and formatting/import-sort pass together in one PR (see [Detailed Implementation Plan](#detailed-implementation-plan)). Merging as a single PR avoids any transient commit on `main` where `black==22.12.0 --check` fails. Because the formatting diff touches only top-of-file imports in five files and four post-docstring blank lines (leaving `cache.py`'s [PR #93](https://github.com/pydata/pydata-google-auth/pull/93) `0600` credential-permission logic untouched), `.git-blame-ignore-revs` is omitted (ignoring a mixed squash commit would also hide `noxfile.py` and `conf.py` config changes).

### 4. Complete Removal of `conda`/`conda-forge` References

Under `NG1`, remove all `conda` and `conda-forge` references across the seven repository files that contain them—[`README.rst`](../../README.rst), [`docs/README.rst`](../README.rst), [`docs/source/install.rst`](../source/install.rst), [`docs/source/contributing.rst`](../source/contributing.rst), [`release-procedure.md`](../../release-procedure.md), [`testing/constraints-3.11.txt`](../../testing/constraints-3.11.txt), and [`python_version_policy.md`](./python_version_policy.md)—fixing adjacent broken prose and stating explicitly that PyPI (`pip install pydata-google-auth`) is the sole official distribution channel. Baseline edit locations live in `PR 3`; verification uses `git grep -i conda -- ':!docs/designs/tooling_modernization.md'`.

### 5. Sphinx `9.2.0` Upgrade and Dual-Host Documentation Deployment

The upgrade (`PR 4`) and GitHub Pages dual-host deployment (`PR 5`) are **strictly separated** so `PR 4` retains single-commit rollback protection for live Read the Docs `oauth.html`, with zero unused `DOCS_TARGET` code until `PR 5` lands.

*   **Sphinx `9.2.0` runtime, install order, and compatibility (`PR 4`):**
    *   Synchronize Python `3.14` (newest named option in Read the Docs v2 `build.tools.python` as of `2026-12-03`; `3.15` is absent) across `noxfile.py` (`TOOL_PYTHON_VERSION = "3.14"`) and [`.readthedocs.yml`](../../.readthedocs.yml), and replace [`docs/requirements-docs.txt`](../requirements-docs.txt) with exact pins for `sphinx==9.2.0` and `alabaster==1.0.0` (dropping the obsolete `sphinx-docfx-yaml` comment and five Sphinx `4.x` `sphinxcontrib-*` compatibility pins `1.0.2`–`2.0.1`, and keeping the `setuptools>=77.0.3` build-backend line). Then regenerate the hash-pinned [`docs/requirements-docs.lock`](../requirements-docs.lock) for Python `3.14` with the command in its header, so the upgrade stays pinned to exact versions and SHA-256 hashes.
    *   Keep the hash-pinned install: `nox -s docs` and [`.readthedocs.yml`](../../.readthedocs.yml) (`build.jobs.install`) install only `docs/requirements-docs.lock` (`--require-hashes --no-deps --only-binary :all:`), which also pins the runtime dependencies and the `setuptools` build backend, then install `pydata_google_auth` itself with `--no-build-isolation --no-deps --no-index`, so no install step resolves an unpinned or unhashed package. Enable `sphinx.fail_on_warning: true` in `.readthedocs.yml` to match `sphinx-build -W`, and log `sphinx-build --version` in `nox -s docs` (which already runs `_log_and_check_env(session)` after installing).
    *   Update [`docs/source/conf.py`](../source/conf.py): named 2-tuples for `intersphinx_mapping` plus `intersphinx_timeout = 15`; `"GH#%s"` captions on both `"issue"` and `"pr"` in `extlinks` (restoring issue numbers across all 30 `:issue:` links in [`changelog.rst`](../source/changelog.rst)); dynamic `version = release = pydata_google_auth.__version__`; `copyright = "PyData Development Team"` (no rolling end year); `html_css_files = ["style.css"]`; remove empty `templates_path`.
    *   Delete [`docs/source/_templates/layout.html`](../source/_templates/layout.html); remove `@import url("theme.css");` from [`docs/source/_static/style.css`](../source/_static/style.css); add `.. meta::` (`:robots: noindex, nofollow`) and wrap the inline `load` listener in [`docs/source/oauth.rst`](../source/oauth.rst); fix `"servcies"` and `:class:` on `READ_WRITE` in [`docs/source/privacy.rst`](../source/privacy.rst); and fix any duplicate-target docstring links in [`pydata_google_auth/auth.py`](../../pydata_google_auth/auth.py) if `-W` flags them.
    *   Keep [`docs/source/index.rst`](../source/index.rst)'s static two-line `google-site-verification` directive unchanged in `PR 4`.
*   **Domain-conditional metadata (`DOCS_TARGET`, introduced in `PR 5`):**
    *   Move `google-site-verification` out of [`docs/source/index.rst`](../source/index.rst) into [`docs/source/conf.py`](../source/conf.py), keyed on `DOCS_TARGET = os.environ.get("DOCS_TARGET", "readthedocs")`. **Fail closed:** raise `ValueError` if `DOCS_TARGET` is not in `{"readthedocs", "ghpages"}`.
    *   **Set `html_baseurl` at module scope in `conf.py`** (not inside `html-page-context`, because Sphinx's `StandaloneHTMLBuilder` computes `context["pageurl"]` from `html_baseurl` *before* `html-page-context` fires). Live Read the Docs serves `latest` as its default version (`https://pydata-google-auth.readthedocs.io/en/latest/`); note Sphinx's `-b html` builder emits `.../en/latest/index.html` for `index.rst`.
    *   Use `setup(app)`'s `html-page-context` hook strictly to append `<meta>` tags to `context["metatags"]`: inject `google-site-verification` when `target == "readthedocs"` and `pagename == "index"`, and inject `<meta name="robots" content="noindex, follow">` when `target == "ghpages"` and `pagename != "oauth"` (including when `doctree is None`, covering generated utility pages `search.html`, `genindex.html`, and `py-modindex.html`).

#### Per-Target Documentation Metadata (`PR 5`)

| Metadata / Behavior | `DOCS_TARGET="readthedocs"` *(default / RTD)* | `DOCS_TARGET="ghpages"` *(GitHub Pages mirror)* | Future Custom Domain *(separate `NG2` design)* |
| :--- | :--- | :--- | :--- |
| `html_baseurl` *(module scope)* | `os.environ.get("READTHEDOCS_CANONICAL_URL", "https://pydata-google-auth.readthedocs.io/en/latest/")` | `https://pydata-google-auth.readthedocs.io/en/latest/` | Custom domain base URL |
| `google-site-verification` *(`index` only)* | RTD token *(see `PR 5`)* | Omitted (`None`) | Domain-specific token |
| `<meta name="robots">` *(`pagename != "oauth"`)* | None *(indexable)* | `noindex, follow` *(even when `doctree is None`)* | None *(indexable)* |
| `oauth.html` *(included on both hosts)* | `noindex, nofollow` *(add `.. meta::` to `oauth.rst` in `PR 4`)*; active `WEBAPP_REDIRECT_URI` | `noindex, nofollow` *(single tag; skip `noindex, follow`)*; preview only — never registered as OAuth redirect URI | Cutover only after custom domain verified |

> **Note:** Leave `sphinx.ext.githubpages` disabled while `html_baseurl` points to `readthedocs.io`, or it writes an incorrect `CNAME` file containing `pydata-google-auth.readthedocs.io`. Under `Source: GitHub Actions`, `actions/deploy-pages` serves the uploaded tarball directly without Jekyll, so no `.nojekyll` file or `include-hidden-files: true` flag is needed.

*   **Minimal permanent HTML assertions in `nox -s docs`:** `noxfile.py` already deletes `docs/source/_build` (`shutil.rmtree(..., ignore_errors=True)`) before every build, preventing stale incremental cache across sequential target runs. Keep permanent assertions thin (no hardcoded duplicate of the 43-character verification token or one-time `GH#99` check): in `PR 4`, verify `oauth.html` and `_static/js/authcodescripts.js` exist and are non-empty, and `oauth.html` contains `noindex, nofollow`; in `PR 5`, validate `DOCS_TARGET` (failing via `session.error` on invalid values) and verify `index.html` contains `<meta name="google-site-verification"` under `readthedocs` and omits it (while containing `noindex, follow`, and `oauth.html` omits `noindex, follow`) under `ghpages`.
*   **Single least-privilege split-job workflow (`.github/workflows/docs.yml`, `PR 5`):**
    *   Consolidate PR validation and `main` deployment into **one** `.github/workflows/docs.yml` file (avoiding duplicate triggers/SHAs and `.yaml`/`.yml` extension drift).
    *   Triggers: `pull_request` (never `pull_request_target`) targeting `main` with `paths:` (including `.github/workflows/docs.yml` itself and omitting `docs/designs/**`; do not mix `paths:` and `paths-ignore:`), `push` to `main` with the same `paths:`, and `workflow_dispatch`. Omit `merge_group` until a GitHub Merge Queue is enabled (`merge_group` also rejects `paths:`).
    *   Top-level `permissions: {}`.
    *   `build` job: `permissions: {contents: read}`, `timeout-minutes: 10`, SHA-pinned `actions/checkout` (`persist-credentials: false`) and `actions/setup-python` (`3.14`), pinned `nox`, runs `DOCS_TARGET=ghpages nox -s docs` (Read the Docs PR previews validate the `readthedocs` target), and uploads `docs/source/_build/html/` via `actions/upload-pages-artifact` only on `push` to `main` or `workflow_dispatch`.
    *   `deploy` job: `needs: build`, `if: github.ref == 'refs/heads/main' && (github.event_name == 'push' || github.event_name == 'workflow_dispatch')`, job-level `concurrency: {group: pages, cancel-in-progress: false}`, `timeout-minutes: 10`, `environment: {name: github-pages, url: ${{ steps.deployment.outputs.page_url }}}`, `permissions: {pages: write, id-token: write}`, no checkout or Python install, SHA-pinned `actions/deploy-pages`.
    *   `.github/dependabot.yml`: monthly `github-actions` updates (`commit-message.prefix: "ci"`) so SHA-pinned workflow actions do not freeze on deprecated Node.js runtimes. *(Not configured for `pre-commit` so Dependabot does not bump `.pre-commit-config.yaml` without updating `RUFF_VERSION` in `noxfile.py`.)*
    *   **One-time admin prerequisite:** Repository admin enables **Settings → Pages → Build and deployment → Source: GitHub Actions** and confirms the `github-pages` environment branch rule allows only `main`.

## Alternatives Considered

### Alternative 1: Keep `setup.py` and `MANIFEST.in` (Patch `long_description_content_type` Only)

*   **Pros:** Smallest diff; retains explicit `MANIFEST.in` `global-exclude` patterns without archive assertions in `nox`.
*   **Cons:** Retains deprecated direct `setup.py` CLI invocations (`lint_setup_py`, `release-procedure.md`), blocks static PEP 621 metadata adoption, and forces `uv pip compile --resolution=lowest --no-build` to keep the `pydata_google_auth.egg-info/requires.txt` workaround.
*   **Reason for Rejection:** Direct `setup.py` commands are deprecated by PyPA, and a seven-module pure-Python package with no compiled extensions gains static metadata parsing (`uv pip compile --no-build`) immediately by moving to `pyproject.toml`.

### Alternative 2: Alternative PEP 517 Build Backends (`hatchling`, `flit-core`, or `uv_build`)

*   **Pros:** `hatchling` supports pure-TOML sdist `only-include` / `exclude`. `flit-core` is a minimal zero-dependency pure-Python backend once `[project] version` is static. `uv_build` integrates with `uv`.
*   **Cons:** `hatchling` departs from `setuptools` (and defaults to packing all non-gitignored files without `only-include`). `uv_build` defaults to a `src/` layout (requiring `module-root = ""`) and is still pre-1.0 (`0.x`).
*   **Reason for Rejection:** Staying on `setuptools` (`setuptools.build_meta`) minimizes backend churn and preserves continuity with `google/bigframes` and existing package discovery semantics while supporting PEP 621, 625, and 639 natively.

### Alternative 3: Dynamic PEP 621 Version (`dynamic = ["version"]`)

*   **Pros:** Keeps one literal version string in [`pydata_google_auth/version.py`](../../pydata_google_auth/version.py) before `release-please` (`NG5`) lands.
*   **Cons:** Forces build-backend evaluation whenever reading metadata, breaking zero-build `uv pip compile --resolution=lowest --no-build pyproject.toml`.
*   **Reason for Rejection:** Static `[project] version` (alongside static `dependencies`) enables zero-build dependency audits; a `tomllib` + `ast` assertion in `nox -s lint` prevents drift until `release-please` (`NG5`) automates both files.

### Alternative 4: Replace `version.py` Literal with `importlib.metadata.version()`

*   **Pros:** Removes version duplication between `pyproject.toml` and `version.py` while keeping `[project] version` static.
*   **Cons:** Raises `PackageNotFoundError` when importing `pydata_google_auth` from an uninstalled git clone (breaking direct `pytest tests/unit` runs), and requires re-running editable install after bumping `version`.
*   **Reason for Rejection:** Keeping the literal in `version.py` with a `nox -s lint` parity check preserves uninstalled-checkout imports, avoids raising `PackageNotFoundError`, and keeps standard targets for future `release-please` (`NG5`).

### Alternative 5: Upgrade `black==22.12.0` and Pin `flake8` Instead of Adopting `ruff`

*   **Pros:** Smaller config diff; preserves `blacken` session name and legacy `.flake8` semantics.
*   **Cons:** Keeps two separate Python tools installed in `nox -s lint` (retaining `black`'s `click`/`packaging` dependency overlap with `google-cloud-testutils`), lacks built-in import sorting, and diverges from `google/bigframes`.
*   **Reason for Rejection:** Consolidating onto a single standalone `ruff` Rust wheel eliminates the `click`/`packaging` overlap, adds import sorting, and unifies contributor tooling with `google/bigframes`.

### Alternative 6: Stricter or Minimal `ruff` Rules (`extend-select = ["I"]` or `["E", "F", "I", "W"]`)

*   **Pros:** `extend-select = ["I"]` keeps Ruff's default `["E4", "E7", "E9", "F"]` checks (such as bare `except:` `E722` and `== None` `E711`) without dropping formatting parity; `["E", "F", "I", "W"]` matches legacy `.flake8` more closely.
*   **Cons:** Diverges textually from `google/bigframes`'s `[tool.ruff.lint] select = ["I", "F"]` configuration; code ported from `bigframes` containing `E711`/`E722` would fail locally.
*   **Reason for Rejection:** Matching `google/bigframes`'s `select = ["I", "F"]` verbatim keeps lint configuration uniform across sibling repositories maintained by the same team. Python `3.12+` already surfaces invalid escapes (`W605`) as `SyntaxWarning` during `pytest`. *(Note: switching to `extend-select = ["I"]` later is a one-line change if `E4`/`E7`/`E9` enforcement is wanted.)*

### Alternative 7: Custom Sync Script (`scripts/sync_pre_commit.py`) or Load-Time Regex YAML Parsing in `noxfile.py`

*   **Pros:** Keeps a single edited `ruff` version literal across `noxfile.py` and `.pre-commit-config.yaml`.
*   **Cons:** A standalone sync script adds maintenance code for one tool pin across 18 Python files. Parsing `.pre-commit-config.yaml` with `re` inside `noxfile.py` couples mandatory `nox` sessions to an optional hook file and breaks on valid YAML changes (`pre-commit autoupdate --freeze` `# frozen:` comments, quoted scalars, or reordered keys).
*   **Reason for Rejection:** Two explicit literals (`RUFF_VERSION` in `noxfile.py` and the SHA-pinned `rev:` in `.pre-commit-config.yaml`) remove both custom script maintenance and YAML-parsing fragility while mirroring how static `version` is maintained in `pyproject.toml` and `version.py`.

### Alternative 8: Split Formatting Into `PR 2a` + `PR 2b` (With `.git-blame-ignore-revs`)

*   **Pros:** Produces a dedicated formatting-only squash-merge SHA suitable for `.git-blame-ignore-revs`.
*   **Cons:** Leaves `main` in a failing `nox -s lint` (`black==22.12.0 --check`) state between `PR 2a` and `PR 2b`, couples rollback of both PRs, and requires passing `ruff` config via ad-hoc CLI overrides in `PR 2a`. In this repo, `ruff==0.17.6` only alters top-of-file imports in five files and four blank lines after docstrings; `cache.py`'s [PR #93](https://github.com/pydata/pydata-google-auth/pull/93) `0600` logic lines are already Black-formatted.
*   **Reason for Rejection:** A single clean-break `PR 2` from `black`/`flake8` to `ruff` keeps `main` lint-passing at every commit and avoids unnecessary PR overhead for a small import/blank-line diff.

### Alternative 9: Omit `.pre-commit-config.yaml` (or Invoke `pre-commit run` Inside `nox -s lint`)

*   **Pros:** Omitting `.pre-commit-config.yaml` removes an optional local tool (`pre-commit`) and skips local `commit-msg` hooks under GitHub squash-merge. Calling `pre-commit run --all-files` inside `nox -s lint` guarantees hook parity.
*   **Cons:** Omitting `.pre-commit-config.yaml` removes opt-in commit-time `ruff` formatting and Conventional Commit validation matching `google/bigframes`. Nesting `pre-commit run` inside `nox -s lint` adds a nested cache, skips untracked files, and conflicts with `lint`'s read-only contract when autofix hooks run.
*   **Reason for Rejection:** Opt-in `.pre-commit-config.yaml` provides immediate local `ruff` and Conventional Commit feedback matching `google/bigframes` without blocking contributors who rely solely on `nox`. Invoking `pre-commit` inside `nox -s lint` was dropped because it skips untracked files and mutates files during a read-only check.

### Alternative 10: Adopt `pyrefly` Type Checking Hook from `google/bigframes`

*   **Pros:** Full parity with `google/bigframes`'s `.pre-commit-config.yaml`.
*   **Cons:** `pydata_google_auth/` has no type annotations today; enabling `pyrefly` adds a dependency and configuration that emit few actionable checks on untyped modules.
*   **Reason for Rejection:** Deferred under `NG6` until downstream needs warrant adding type annotations.

### Alternative 11: Retain User-Facing `conda install` Docs or Post-Release `conda-forge` Link

*   **Pros:** Documents an existing community channel for conda users and reminds release maintainers of `conda-forge/pydata-google-auth-feedstock`.
*   **Cons:** Implies official maintainer ownership and release duties that conflict with organizational restrictions (`NG1`).
*   **Reason for Rejection:** Organizational policy prohibits the maintainer team from engaging with `conda` or `conda-forge`; all seven repository files remove `conda` references and designate PyPI as the sole official channel.

### Alternative 12: Keep Docs and Tooling on Python `3.11` with `sphinx==9.0.4`

*   **Pros:** Derives every `nox` session from `DEFAULT_PYTHON_VERSION` (`"3.11"`) without adding `TOOL_PYTHON_VERSION`.
*   **Cons:** Caps Sphinx at `9.0.4` (`2025-12-04`; `9.2.0` requires Python `>=3.13`), leaving another Sphinx upgrade queued as Python `3.11`/`3.12` exit support.
*   **Reason for Rejection:** Moving all five tooling and docs sessions together onto `TOOL_PYTHON_VERSION = "3.14"` in `PR 4` preserves single-interpreter contributor usability (`3.14` runs `lint`, `format`, `lint_packaging`, `cover`, `docs`, and `unit-3.14`), matches the newest named Read the Docs v2 Python (`3.14`), and lands current `sphinx==9.2.0` alongside the `conf.py` fixes rather than queuing a second Sphinx upgrade.

### Alternative 13: Defer GitHub Pages Dual Deploy Until Custom-Domain Cutover (or Use RTD Custom Domains Only)

*   **Pros:** Eliminates `.github/workflows/docs.yml`, `DOCS_TARGET`, and shared-origin `pydata.github.io` exposure now. Read the Docs also supports custom domains with managed HTTPS certificates and versioned docs.
*   **Cons:** Defers validating the GitHub Actions Pages pipeline and target-scoped `conf.py` hooks until the `NG2` custom-domain migration; using RTD custom domains diverges from GitHub Pages hosting used across sibling repos (`google/bigframes`).
*   **Reason for Rejection:** Deploying the `noindex` GitHub Pages mirror now validates the split-job build/deploy pipeline and `oauth.html` rendering before attaching and verifying a custom domain, which is a prerequisite before changing `WEBAPP_REDIRECT_URI` (`NG2`). Isolating `DOCS_TARGET` in `PR 5` keeps the Sphinx upgrade (`PR 4`) independent and easy to revert if needed. *(Note: omitting `oauth.rst` from GitHub Pages prevents verifying live `oauth.html` / `authcodescripts.js` hosting on GitHub Pages prior to custom-domain cutover; versioned Pages docs remain out of scope per `NG3`.)*

## Risks & Mitigations

| Risk / Failure Mode | Impact | Trigger | Mitigation |
| :--- | :--- | :--- | :--- |
| **Shared-origin OAuth code theft on `pydata.github.io`** | XSS in any sibling `pydata.github.io/<repo>` site could script `oauth.html?code=...` and steal an OAuth code. | Registering `pydata.github.io/pydata-google-auth/oauth.html` in Google Cloud OAuth settings. | Security invariant: never register `pydata.github.io` as an authorized redirect URI. Omit `google-site-verification` on GitHub Pages until a dedicated custom domain is configured and verified (`NG2`). |
| **Arbitrary-text reflection / clipboard phishing on `pydata.github.io`** | Even unregistered, `.../oauth.html?code=<text>` reflects attacker-supplied text under a trusted heading with a one-click `Copy` button. | Including `oauth.rst` on `pydata.github.io` for pre-cutover rendering verification. | Marked `noindex, nofollow` on both hosts; same behavior already exists on Read the Docs. Runtime hardening (`?code=` scrubbing, `no-referrer`, disabled `Copy` when absent) is tracked in [Future Improvements](#future-improvements). |
| **Unpinned PyPI transitives in `.github/workflows/docs.yml`** | A compromised PyPI package executed during `build` could inject persistent JS into deployed static HTML on shared `pydata.github.io` (same-origin across sibling PyData repos). | Replacing the hash-pinned `docs/requirements-docs.lock` install with an unhashed `docs/requirements-docs.txt` install when bumping Sphinx (`PR 4`), or installing `nox` transitives during `build`. | Job splitting protects only the OIDC / `pages: write` token—it does **not** stop a poisoned build artifact from being deployed. `nox -s docs` installs Sphinx, its transitives (`docutils`, `jinja2`, etc.), the PEP 517 `setuptools>=77.0.3` backend, and all runtime dependencies only from `docs/requirements-docs.lock` (`--require-hashes --no-deps --only-binary :all:`); regenerate the lockfile in the same PR whenever `docs/requirements-docs.txt` or the `pyproject.toml` dependencies change. `nox==2026.10.20` is pinned, but its transitives are accepted as residual risk for the unindexed staging mirror until a hash-locked `nox` install ([Future Improvements](#future-improvements)) or a dedicated custom domain (`NG2`) lands. |
| **Live Read the Docs `oauth.html` breakage** | Breaks `use_local_webserver=False` auth for downstream users (`pandas-gbq`, Jupyter magics `%%bigquery`, `%%bqsql`, `%%spanner_graph`). | Sphinx `9.2.0` template or JS loading regression on merge to `main`. | Run `nox -s docs` assertions, RTD PR preview, and `http://localhost` browser test of `oauth.html?code=TEST_CODE_123`. Keep `PR 4` strictly free of `DOCS_TARGET` edits for clean single-commit `git revert`. |
| **RTD bypasses `nox -s docs` HTML assertions** | RTD invokes `sphinx-build` directly, skipping `noxfile.py` post-build checks (and `READTHEDOCS_CANONICAL_URL`). | Merging doc changes without running `nox -s docs` locally. | Run `nox -s docs` locally under both targets before merging `PR 4`/`PR 5` and inspect live RTD PR previews. |
| **No active PR CI for `lint` / `lint_packaging` & legacy CircleCI breakage** | Packaging, `ruff`, version parity, and `lower-bound-checker` checks run only locally until `NG4`. Adding `nox.needs_version = ">=2024.3.2"` fails remaining legacy CircleCI jobs if `thekevjames/nox` bundles an older release. | Legacy `.circleci/config.yml` is unmaintained and non-blocking (`NG4`). | Run `nox -s lint`, `nox -s lint_packaging`, and `nox -s unit-<ver>` locally before merging until GitHub Actions CI migration (`NG4`) lands. |
| **Dropped `E`/`W` lint checks (`select = ["I", "F"]`)** | Bare `except:` (`E722`), `== None` (`E711`), `E731`, and invalid escapes (`W605`) are not checked by `nox -s lint`. | Matching `google/bigframes`'s `["I", "F"]` rule set verbatim. | Trade-off for cross-repo consistency with `google/bigframes`; Python `3.12+` raises `SyntaxWarning` on invalid escapes during `pytest`. Revisit (e.g., `extend-select = ["I"]`) if issues arise. |
| **`ruff` version skew across two literals or vs. `bigframes`** | Minor formatting differences if `RUFF_VERSION` in `noxfile.py` and `.pre-commit-config.yaml` diverge, or versus `bigframes` (`0.17.6` vs. `0.14.14`). | Updating only one file during a `ruff` bump (Dependabot excludes `pre-commit` to avoid partial bumps). | Update both literals together in one PR and run `nox -s lint` + `pre-commit run --all-files`. |
| **Future `python_version` marker skew in `lint()`** | `lint()` executes on Python `3.14` while checking `testing/constraints-3.11.txt`; `importlib.metadata` reflects `3.14` markers. | Adding a `python_version`-scoped runtime dependency later. | Zero `python_version` markers exist today, and `lower-bound-checker` already ignores markers (see `python_version_policy.md` Future Improvements). |
| **Orphaned external `conda-forge` feedstock** | The next release's PEP 625 sdist rename, PEP 639 build dependency, and 6 CVE overrides may break autotick bot PRs, leaving conda users on `1.9.1` (missing [PR #93](https://github.com/pydata/pydata-google-auth/pull/93)'s `0600` fix). | Organizational constraints (`NG1`) prohibit engaging with `conda`. | State explicitly in `README.rst` and `install.rst` that PyPI is the sole official channel maintained by this repository. |
| **Static version drift (`pyproject.toml` vs. `version.py`)** | Built wheel version disagrees with `pydata_google_auth.__version__`. | Manual release edit touching only one file before `release-please` (`NG5`). | Automated `tomllib` + `ast` parity check in `nox -s lint`, plus two-file reminder in `release-procedure.md`. |
| **PEP 639 Core Metadata `2.4` upload error** | `twine check` or `twine upload` fails on older local `twine`. | Running `twine < 6.1.0` locally during release. | Require `twine>=6.1.0` in `nox -s lint_packaging` and `release-procedure.md`. |
| **Transient `intersphinx` HTTP outage under `-W` / `fail_on_warning`** | Fails `.github/workflows/docs.yml`, RTD PR previews, or historical `stable` rebuilds (including emergency `oauth.html` updates). | Upstream 503/timeout or renamed symbol on `docs.python.org`, `google-auth`, or `google-auth-oauthlib`. | Set `intersphinx_timeout = 15` and `timeout-minutes: 10`; retry via PR re-run, `workflow_dispatch`, or manual RTD rebuild. If outages recur, add one-line `suppress_warnings = ["intersphinx"]` to `conf.py` (keeps `-W` strict on internal RST without checked-in binary `.inv` files). |

## Non-Functional Requirements

*   **Security and privacy:** Least-privilege GitHub Actions (`permissions: {}` top-level; `pages: write` and `id-token: write` isolated to the `deploy` job on the `main`-only `github-pages` environment; `persist-credentials: false`; SHA-pinned actions; no `pull_request_target`). Never register `pydata.github.io` as an authorized Google OAuth2 redirect URI. Never commit PyPI tokens.
*   **Performance, quota, and footprint:** Replacing `black` + `flake8` with a single `ruff` wheel eliminates multi-package Python linter installs; `uv|virtualenv` skips `pip` seeding when `uv` is installed without requiring `uv`. GitHub Actions doc runs are estimated at ~30–60 seconds and ~5–15 MB of HTML artifacts on public `ubuntu-latest` runners (unmeasured projections; bounded by `timeout-minutes: 10`, the 1 GB Pages artifact limit, and the 100 GB/month bandwidth soft cap).
*   **Rollout and rollback:** Staged across six single-concern PRs (`PR 0`–`PR 5`). Pre-release rollback must follow reverse dependency order (see [Merge Order and Rollback Sequence](#merge-order-and-rollback-sequence)); reverting `.pre-commit-config.yaml` requires contributors who installed hooks to run `pre-commit uninstall --hook-type pre-commit --hook-type commit-msg`, and reverting `PR 5` also requires manually disabling GitHub Pages in repository settings. Post-PyPI upload rollback requires a follow-up patch release (PyPI forbids overwrites). Read the Docs rollback via `git revert` triggers a rebuild; disabling GitHub Pages does not affect Read the Docs or `WEBAPP_REDIRECT_URI`.

## Additional Resources

*   [`python_version_policy.md`](./python_version_policy.md) *(companion living policy and minimum-dependency runbook)*
*   [`google/bigframes`](https://github.com/google/bigframes) *(reference snapshot for `ruff`, `.pre-commit-config.yaml`, and GitHub Pages workflow shape, fetched `2026-12-03`)*
*   [`google-cloud-testutils` (`lower-bound-checker`)](https://github.com/googleapis/google-cloud-python/tree/main/packages/google-cloud-testutils)
*   [PEP 621 — Storing project metadata in `pyproject.toml`](https://peps.python.org/pep-0621/)
*   [PEP 625 — Filename of a Source Distribution](https://peps.python.org/pep-0625/)
*   [PEP 639 — Improving License Clarity with Better Package Metadata](https://peps.python.org/pep-0639/)
*   [PyPA `build` documentation](https://build.pypa.io/)
*   [Read the Docs v2 configuration reference](https://docs.readthedocs.com/platform/stable/config-file/v2.html)
*   [Ruff documentation (Astral)](https://docs.astral.sh/ruff/)

## Future Improvements

*   **Custom domain and `WEBAPP_REDIRECT_URI` migration (`NG2`):** Separate design covering DNS setup, adding the domain-specific verification token to `conf.py`'s `DOCS_TARGET` map, flipping `html_baseurl` and removing `noindex`, verifying the custom domain live *before* updating `WEBAPP_REDIRECT_URI`, maintaining Read the Docs's legacy `/en/latest/oauth.html` redirect tail for older installed wheels, and hardening `oauth.html` (self-hosted logo, `no-referrer`, `history.replaceState` `?code=` scrubbing, disabling `Copy` when `?code=` is absent).
*   **Hash-locked `nox` install in `.github/workflows/docs.yml`:** `nox -s docs` already installs only from the SHA-256 hash-pinned `docs/requirements-docs.lock` ([PR #97](https://github.com/pydata/pydata-google-auth/pull/97)); also hash-lock the workflow's `nox==2026.10.20` install so `nox`'s transitive dependencies cannot pull unverified wheel updates.
*   **General CI/CD migration (`NG4`) and `release-please` (`NG5`):** Move unit/lint suites off legacy CircleCI to GitHub Actions (including enforcing Conventional Commits on squash-merge PR titles) and adopt `release-please` + PyPI Trusted Publishing.
*   **Static typing (`NG6`):** Evaluate adding type annotations and `pyrefly` once downstream needs warrant it.

--------------------------------------------------------------------------------

## Detailed Implementation Plan

*Staged across six single-concern PRs — `PR 0`, `PR 1`, `PR 2`, `PR 3`, `PR 4`, `PR 5` — so each PR scopes verification and rollback to one subsystem, `python_version_policy.md` stays accurate at every commit on `main`, and all tooling/docs sessions remain on a single Python interpreter at every commit (`3.11` through `PR 3`, `3.14` from `PR 4` onward). All line-number citations (`Lxx`) below reference baseline commit `4d15195` on `main` (earlier PRs shift lines in multi-PR files; match by section heading or symbol).*

### Merge Order and Rollback Sequence

*   **Required merge order:** `PR 0` (independent) → `PR 1` → `PR 2` → `PR 3` (independent after `PR 1`, best after `PR 2`) → `PR 4` → `PR 5`.
    *   `PR 2` depends on `PR 1` (`pyproject.toml` exists for `[tool.ruff]`).
    *   `PR 4` depends on `PR 1` (`_log_and_check_env` exists) and `PR 2` (`ruff` lint replaces `black==22.12.0` before moving `lint` to Python `3.14`).
    *   `PR 5` depends on `PR 4` (`sphinx==9.2.0` on Python `3.14`).
*   **Reverse-order rollback:**
    *   Reverting **`PR 5`** removes `.github/workflows/docs.yml`, `.github/dependabot.yml`, and `DOCS_TARGET` (restoring static `google-site-verification` in `index.rst`). **Manual step required:** `git revert` does not remove already-published GitHub Pages HTML—disable/unpublish Pages under **Settings → Pages** to take down `https://pydata.github.io/pydata-google-auth/`.
    *   Reverting **`PR 4`** requires reverting `PR 5` first (otherwise `.github/workflows/docs.yml` runs `sphinx==4.5.0` on Python `3.14` and crashes on removed `imghdr`).
    *   Reverting **`PR 2`** after `PR 4` requires reverting `PR 4`'s `TOOL_PYTHON_VERSION = "3.14"` binding on `lint` (or reverting `PR 4` first). Contributors who installed hooks must run `pre-commit uninstall --hook-type pre-commit --hook-type commit-msg`.
    *   Reverting **`PR 1`** requires reverting `PR 2`, `PR 4`, and `PR 5` first (they depend on `pyproject.toml` and `_log_and_check_env`).

### Unified Write Allowlist (Repository-Relative Paths)

Files touched across multiple PRs appear once below. Existing files use relative Markdown links resolved from `docs/designs/`; to-be-created files appear in backticks. `Modify (conditional)` marks Python modules edited only if `ruff` changes formatting/imports (`PR 2`), `ruff` flags `F401` (`auth.py:7` in `PR 2`), or `sphinx-build -W` flags docstring targets (`auth.py` in `PR 4`).

*(Note on links to deleted files: relative links inside `docs/designs/tooling_modernization.md` to `setup.py`, `MANIFEST.in`, `.flake8`, and `_templates/layout.html` resolve at `PR 0`; because all non-superseded designs are living documents, convert deleted-file links to plain backticks as files are removed or during a follow-up `/egm-drift` pass.)*

| Action | Repository-Relative Path | PR(s) |
| :--- | :--- | :--- |
| Create | `docs/designs/tooling_modernization.md` | PR 0, PR 1 *(links)*, PR 2 *(links)*, PR 4 *(links)*, PR 5 *(status)* |
| Create | `docs/designs/README.md` | PR 0, PR 5 *(status)* |
| Create | `pyproject.toml` | PR 1, PR 2 |
| Create | `.pre-commit-config.yaml` | PR 2 |
| Create | `.github/workflows/docs.yml` | PR 5 |
| Create | `.github/dependabot.yml` | PR 5 |
| Delete | `setup.py` | PR 1 |
| Delete | `MANIFEST.in` | PR 1 |
| Delete | [`.flake8`](../../.flake8) | PR 2 |
| Delete | [`docs/source/_templates/layout.html`](../source/_templates/layout.html) *(and empty `_templates/`)* | PR 4 |
| Modify | [`CONTRIBUTING.md`](../../CONTRIBUTING.md) | PR 0 |
| Modify | [`python_version_policy.md`](./python_version_policy.md) | PR 0, PR 1, PR 2, PR 3, PR 4, PR 5 |
| Modify | [`noxfile.py`](../../noxfile.py) | PR 1, PR 2, PR 4, PR 5 |
| Modify | [`release-procedure.md`](../../release-procedure.md) | PR 1, PR 3 |
| Modify | [`testing/constraints-3.11.txt`](../../testing/constraints-3.11.txt) | PR 1, PR 3 |
| Modify | [`.gitignore`](../../.gitignore) | PR 2 |
| Modify | [`docs/source/conf.py`](../source/conf.py) | PR 2, PR 4, PR 5 |
| Modify | [`docs/source/contributing.rst`](../source/contributing.rst) | PR 0, PR 2, PR 3, PR 4, PR 5 |
| Modify | [`README.rst`](../../README.rst) | PR 3 |
| Modify | [`docs/README.rst`](../README.rst) | PR 3, PR 4 |
| Modify | [`docs/source/install.rst`](../source/install.rst) | PR 3 |
| Modify | [`docs/requirements-docs.txt`](../requirements-docs.txt) | PR 4 |
| Modify | [`docs/requirements-docs.lock`](../requirements-docs.lock) | PR 4 |
| Modify | [`.readthedocs.yml`](../../.readthedocs.yml) | PR 4 |
| Modify | [`docs/source/_static/style.css`](../source/_static/style.css) | PR 4 |
| Modify | [`docs/source/oauth.rst`](../source/oauth.rst) | PR 4 |
| Modify | [`docs/source/privacy.rst`](../source/privacy.rst) | PR 4 |
| Modify | [`docs/source/index.rst`](../source/index.rst) | PR 5 |
| Modify | [`docs/source/intro.rst`](../source/intro.rst) | PR 5 |
| Modify *(conditional)* | [`pydata_google_auth/__init__.py`](../../pydata_google_auth/__init__.py) | PR 2 |
| Modify *(conditional)* | [`pydata_google_auth/__main__.py`](../../pydata_google_auth/__main__.py) | PR 2 |
| Modify *(conditional)* | [`pydata_google_auth/_webserver.py`](../../pydata_google_auth/_webserver.py) | PR 2 |
| Modify *(conditional)* | [`pydata_google_auth/auth.py`](../../pydata_google_auth/auth.py) | PR 2 *(fmt / `F401` if flagged)*, PR 4 *(docstring links if `-W` flags)* |
| Modify *(conditional)* | [`pydata_google_auth/cache.py`](../../pydata_google_auth/cache.py) | PR 2 |
| Modify *(conditional)* | [`pydata_google_auth/exceptions.py`](../../pydata_google_auth/exceptions.py) | PR 2 |
| Modify *(conditional)* | [`pydata_google_auth/version.py`](../../pydata_google_auth/version.py) | PR 2 *(fmt only; `__version__` literal unchanged)* |
| Modify *(conditional)* | [`tests/__init__.py`](../../tests/__init__.py) | PR 2 |
| Modify *(conditional)* | [`tests/system/__init__.py`](../../tests/system/__init__.py) | PR 2 |
| Modify *(conditional)* | [`tests/system/test_auth.py`](../../tests/system/test_auth.py) | PR 2 |
| Modify *(conditional)* | [`tests/unit/__init__.py`](../../tests/unit/__init__.py) | PR 2 |
| Modify *(conditional)* | [`tests/unit/test_auth.py`](../../tests/unit/test_auth.py) | PR 2 |
| Modify *(conditional)* | [`tests/unit/test_cache.py`](../../tests/unit/test_cache.py) | PR 2 |
| Modify *(conditional)* | [`tests/unit/test_version.py`](../../tests/unit/test_version.py) | PR 2 |
| Modify *(conditional)* | [`tests/unit/test_webserver.py`](../../tests/unit/test_webserver.py) | PR 2 |

*(Total distinct allowlisted paths: **44** — **6 created**, **4 deleted**, **19 modified directly**, plus **15 conditionally modified Python modules** [14 eligible for `PR 2` formatting/import sorting only, plus `pydata_google_auth/auth.py`, which is also eligible for `F401` removal in `PR 2` and docstring-link edits in `PR 4`]. **Explicitly untouched:** [`.circleci/config.yml`](../../.circleci/config.yml), `README.rst` CircleCI badge [`L55–L56`, deferred to `NG4`], `WEBAPP_REDIRECT_URI` at `pydata_google_auth/auth.py:25`, [`docs/source/_static/js/authcodescripts.js`](../source/_static/js/authcodescripts.js) runtime logic, `testing/constraints-3.12.txt`–`3.15.txt` empty placeholders, [`LICENSE.txt`](../../LICENSE.txt), [`AUTHORS.md`](../../AUTHORS.md), [`codecov.yml`](../../codecov.yml), [`docs/source/changelog.rst`](../source/changelog.rst), [`docs/source/api.rst`](../source/api.rst), [`docs/source/cli.rst`](../source/cli.rst), and [`docs/source/Makefile`](../source/Makefile).)*

### Target Files to Create, Modify, or Delete (Ordered Sequence)

#### PR 0 — Design Document and Design Index

1.  **`docs/designs/tooling_modernization.md`** *(Create — Documentation)*: Commit this design document outside `docs/source/` so Sphinx builds and PyPI sdists exclude it.
2.  **`docs/designs/README.md`** *(Create — Documentation)*: Create the single design index (`NG9` in [`python_version_policy.md`](./python_version_policy.md)) documenting that all non-superseded designs are living documents kept in sync with `/egm-drift` (`Draft`, `Approved`, `Active`, `Superseded`—linking any superseded design to its replacement), listing `./python_version_policy.md` (`Active`) and `./tooling_modernization.md` (`Approved`; update both files to `Active` in `PR 5`), with date, author, and one-line scope. **Important:** phrase `tooling_modernization.md`'s scope without the word `conda` (e.g., *"PEP 621/639 packaging, `ruff`, single official PyPI distribution channel, Sphinx `9.2.0`, and GitHub Pages mirror"*) so `PR 3`'s `git grep -i conda` check passes.
3.  **[`CONTRIBUTING.md`](../../CONTRIBUTING.md)** *(Modify — Documentation)*: Under `## Maintainer Documentation`, add a relative Markdown link to `./docs/designs/README.md` alongside the existing living-policy link (let `docs/designs/README.md` index individual designs rather than maintaining a three-way link list).
4.  **[`docs/source/contributing.rst`](../source/contributing.rst)** *(Modify — Documentation)*: Under `Maintainer documentation`, add an anonymous absolute link (`https://github.com/pydata/pydata-google-auth/blob/main/docs/designs/README.md` with `__`) so links do not return HTTP 404 on Read the Docs or GitHub Pages and avoid Sphinx `-W` duplicate-target warnings.
5.  **[`python_version_policy.md`](./python_version_policy.md)** *(Modify — Living Policy Doc)*: Update `G6` ("one living document"), `NG9` (index deferral note), and `L240`'s parenthetical to include `docs/designs/README.md`.

#### PR 1 — Declarative PEP 621/639 Packaging (`pyproject.toml`) and Backend-Neutral `nox`

6.  **`pyproject.toml`** *(Create — Build and Package Metadata)*:
    *   `[build-system]`: `requires = ["setuptools>=77.0.3"]`, `build-backend = "setuptools.build_meta"`.
    *   `[project]`: `name = "pydata-google-auth"`, `version = "1.9.1"`, `description = "PyData helpers for authenticating to Google APIs"`, `readme = {file = "README.rst", content-type = "text/x-rst"}`, `requires-python = ">=3.11"`, `license = "BSD-3-Clause"`, `license-files = ["LICENSE.txt"]`, `authors = [{name = "The PyData Development Team", email = "pydata@googlegroups.com"}]`, `keywords = ["data"]`.
    *   `classifiers`: copy all classifiers from `setup.py` (`L66–L79`) **except** `"License :: OSI Approved :: BSD License"`.
    *   `[project.urls]`: `Homepage = "https://github.com/pydata/pydata-google-auth"`, `Repository = "https://github.com/pydata/pydata-google-auth"`, `Documentation = "https://pydata-google-auth.readthedocs.io/en/latest/"`, `Changelog = "https://pydata-google-auth.readthedocs.io/en/latest/changelog.html"`.
    *   `dependencies`: copy all 9 lowercase hyphenated entries verbatim from `setup.py` (`L25–L55`), keeping the `# Policy:` header (`L23–L24`), `# Direct dependencies` (`L26`), `# Transitive CVE overrides` (`L30`), and all standalone `# Parent / Advisories / Removal trigger` comments. Omit `[project.scripts]`.
    *   `[tool.setuptools.packages.find]`: `include = ["pydata_google_auth*"]`.
    *   *Rationale:* Replaces legacy `setup.py` with static `pyproject.toml` metadata, adds `Description-Content-Type: text/x-rst`, adopts a PEP 639 SPDX license expression, excludes `tests/`, and enables zero-build `uv pip compile`.
7.  **`setup.py`** *(Delete — Legacy Build Script)*: Delete after capturing the pre-migration baseline artifact diff.
8.  **`MANIFEST.in`** *(Delete — Legacy Sdist Manifest)*: Delete once `license-files`, isolated `setuptools`, and `lint_packaging` archive checks replace it.
9.  **[`noxfile.py`](../../noxfile.py)** *(Modify — Task Runner)*:
    *   Set `nox.needs_version = ">=2024.3.2"` and `nox.options.default_venv_backend = "uv|virtualenv"` so `nox` uses unseeded `uv` virtual environments when `uv` is installed and falls back to `virtualenv` otherwise.
    *   Extract `_log_and_check_env(session)` and call it from `default()` (`L110–L111`) and `system()` (`L160–L161`): run `uv pip list --python <session.virtualenv.location>` and `uv pip check --python <session.virtualenv.location>` (`external=True`) when `session.venv_backend == "uv"`, and `python -m pip list` / `python -m pip check` otherwise.
    *   Remove `"setup.py"` from `BLACK_PATHS` (`L23`).
    *   In `lint()`, run a `session.run("python", "-c", ...)` check (executing inside the `3.11` session so host `nox` on Python `3.10` does not fail importing `tomllib`) that loads `[project]["version"]` via `tomllib`, parses `__version__` from `pydata_google_auth/version.py` via `ast.parse` + `ast.literal_eval` (no `exec()` and no `import pydata_google_auth.version`), and exits nonzero printing both values on mismatch.
    *   Rename `lint_setup_py` → `lint_packaging` in `nox.options.sessions` (`L42`) and its function definition (`L89`): install `"build>=1.2.0"` and `"twine>=6.1.0"`; create/clear a fresh subdirectory inside `session.create_tmp()` (`shutil.rmtree` first so `nox -r` never reuses stale archives); run `python -m build --outdir <build_dir>` (passing `--installer uv` when `session.venv_backend == "uv"`); assert `len(sdists) == 1` and `len(wheels) == 1`; run `twine check --strict` on the expanded paths; inspect sdist (`tarfile`) to confirm `pydata_google_auth-<ver>/pyproject.toml`, `README.rst`, `LICENSE.txt`, and `pydata_google_auth/*.py` exist; inspect wheel (`zipfile`) to confirm `pydata_google_auth/*.py` and `*.dist-info/licenses/LICENSE.txt` exist; and confirm neither archive contains `docs/`, `tests/`, `testing/`, `__pycache__/`, or `*.pyc`.
    *   *Rationale:* Eliminates unseeded `uv` `pip` crashes, catches static version drift, keeps `./dist/` unmodified, and verifies sdist/wheel invariants without bloating `noxfile.py`.
10. **[`release-procedure.md`](../../release-procedure.md)** *(Modify — Maintainer Runbook)*:
    *   Update version-bump step (`L5`) to edit both `pyproject.toml` and `pydata_google_auth/version.py` (noting `nox -s lint` checks parity).
    *   Add `git status --porcelain` clean-worktree check before building.
    *   Replace `git clean -xfd` (`L17`) with `rm -rf dist build *.egg-info`.
    *   Replace `python setup.py sdist bdist_wheel` (`L18`) with `python -m build` (noting PyPI package `build`, e.g., `pip install "build>=1.2.0" "twine>=6.1.0"` or `uvx --from build pyproject-build`), followed by `twine check --strict dist/*`.
    *   Replace the TestPyPI install command (`L26`) with a two-step isolated venv install: install runtime dependencies from `https://pypi.org/simple` first, then `pip install --no-deps --index-url https://test.pypi.org/simple/ pydata-google-auth==x.x.x`.
    *   Move `git tag -a x.x.x -m 'Version x.x.x'` (`L9`) and `git push upstream main x.x.x` (replacing `--tags` at `L13`) *after* TestPyPI verification passes and before final `twine upload dist/*` (`L30`).
    *   Update `from setup.py` on `L37` to `from pyproject.toml` (until `PR 3` removes `L32–L37`).
    *   *Rationale:* Prevents wiping local `.venv/`/`.nox/`, eliminates the deprecated `setup.py` build command, removes TestPyPI dependency confusion, and avoids tagging before verification passes.
11. **[`testing/constraints-3.11.txt`](../../testing/constraints-3.11.txt)** *(Modify — Lower-Bound Constraints)*: Replace `setup.py INSTALL_REQUIRES` (`L1`) with `pyproject.toml [project] dependencies` and `setup.py` (`L7`) with `pyproject.toml`, keeping standalone `#` comments only (`lower-bound-checker` rejects inline `#`).
12. **[`python_version_policy.md`](./python_version_policy.md)** *(Modify — Living Policy Doc)*:
    *   Update relative links `L16, L92, L233` (`../../setup.py` → `../../pyproject.toml`) and replace the deleted `../../MANIFEST.in` link (`L38`) with plain text describing `pyproject.toml` + `lint_packaging`.
    *   Update active prose/Mermaid/checklist references: `INSTALL_REQUIRES` → `[project] dependencies`, `python_requires` → `requires-python` (`L63, L101, L233, L257`), `python -m pip list`/`check` (`L106, L133, L197`) → `_log_and_check_env`, `lint_setup_py` → `lint_packaging`, and `setup.py` deferral notes (`L52, L359`). Keep pre-migration `The Problem` history (`L35–L37, L46, L161, L173, L284`) labeled as historical snapshot context.
    *   Update §4, `CUJ 2`, and runbook `uv pip compile --resolution=lowest --no-build` commands from `pydata_google_auth.egg-info/requires.txt` to `pyproject.toml` (with `-o` and `-r`).
    *   Fix `L340` parenthetical to state `[build-system]` requires PEP 517 build isolation.

#### PR 2 — Clean-Break Migration to `ruff`, `.pre-commit-config.yaml`, and `uv` Contributor Docs

13. **`pyproject.toml`** *(Modify — Tool Configuration)*: Add `[tool.ruff]` (`line-length = 88`, omitting `target-version`), `[tool.ruff.lint]` (`select = ["I", "F"]`), and `[tool.ruff.lint.isort]` (`known-first-party = ["pydata_google_auth"]`). *Rationale:* Single configuration source for linting and formatting matching `google/bigframes`.
14. **[`.flake8`](../../.flake8)** *(Delete — Legacy Linter Config)*: Delete; `ruff` replaces `flake8`.
15. **`.pre-commit-config.yaml`** *(Create — Optional Local Hooks)*:
    *   Top-level: `default_install_hook_types: [pre-commit, commit-msg]` and `default_stages: [pre-commit]`.
    *   `repo: https://github.com/astral-sh/ruff-pre-commit`, `rev: 9026c9127e153371d7a78dfcb0c45ae2046a3d10  # v0.17.6` with `- id: ruff-check` (`args: [--fix]`) and `- id: ruff-format`, both with `files: ^(docs|pydata_google_auth|tests)/|^noxfile\.py$` and no CLI rule overrides.
    *   `repo: https://github.com/compilerla/conventional-pre-commit`, `rev: 33b50eb042bee26eac0ee96ad84aa9c1b4dccdd8  # v4.5.0` with `- id: conventional-pre-commit`, `stages: [commit-msg]`, default `args` (no custom type override).
    *   *Rationale:* SHA-pins both optional hook repos, avoids deprecated `- id: ruff`, and activates both stages on bare `pre-commit install`.
16. **[`.gitignore`](../../.gitignore)** *(Modify — Ignore Rules)*: Add `.venv/`, `venv/`, and `.ruff_cache/`.
17. **[`docs/source/conf.py`](../source/conf.py)** *(Modify — Docs Config)*: Remove unused `import os` and `import sys` (`L17–L18`) to clear `F401` (`PR 5` re-adds `import os` when introducing `DOCS_TARGET`).
18. **[`noxfile.py`](../../noxfile.py)** *(Modify — Task Runner)*:
    *   Replace `BLACK_VERSION` and `BLACK_PATHS` (`L22–L23`) with explicit literal `RUFF_VERSION = "ruff==0.17.6"` and `LINT_PATHS = ["docs", "pydata_google_auth", "tests", "noxfile.py"]`.
    *   Update `lint()` (staying on `DEFAULT_PYTHON_VERSION` `"3.11"` until `PR 4`): install `RUFF_VERSION` and `"google-cloud-testutils>=1.7.1"`, **retain** `session.install("--no-deps", "-e", ".")` (`L58`), run `ruff check` and `ruff format --check` on `*LINT_PATHS` without CLI rule overrides, run the `tomllib` + `ast` version parity check, and run `lower-bound-checker check`.
    *   Replace `blacken()` (`L79`) with `format()` (on `DEFAULT_PYTHON_VERSION` until `PR 4`, excluded from `nox.options.sessions`): install only `RUFF_VERSION`, run `ruff check --fix` before `ruff format` on `*LINT_PATHS` without CLI rule overrides.
    *   *Rationale:* Two explicit `ruff` literals eliminate custom sync scripts and YAML parsing while removing `black`/`flake8` dependency conflicts and aligning session naming with `google/bigframes`.
19. **Python modules in `LINT_PATHS`** *(Modify conditional — Clean-Break Formatting and Import Sort)*: Run `nox -s format` across all 17 remaining Python files (`pydata_google_auth/*.py`, `tests/**/*.py`, `noxfile.py`, `docs/source/conf.py`). Expected `I001` targets: `pydata_google_auth/__init__.py`, `pydata_google_auth/auth.py`, `tests/unit/test_auth.py`, `tests/unit/test_cache.py`, `tests/unit/test_webserver.py`, plus post-docstring blank lines (`auth.py:334, 593`, `cache.py:211`, `test_cache.py:93`). Also verify whether `import google.oauth2.credentials` at `pydata_google_auth/auth.py:7` (referenced only in a docstring at `L326`) triggers `F401`; remove it if flagged. Commit only modified files.
20. **[`docs/source/contributing.rst`](../source/contributing.rst)** *(Modify — Contributor Guide)*:
    *   Add a short Quickstart and tool-roles table defining which tool (`uv`, `nox`, `pre-commit`, `ruff`) handles each step, including `pre-commit install` and `pre-commit run --all-files`.
    *   Replace bare `nox` instructions with targeted single-interpreter commands (`uv python install 3.11`, `nox -s unit-3.11`, `nox -s lint`, `nox -s lint_packaging`, `nox -s format`, `nox -s docs`), noting `nox>=2024.3.2` (`L282`) and `NOX_DOWNLOAD_PYTHON=never` / `UV_PYTHON_DOWNLOADS=never` for offline environments.
    *   Show `uv venv` + `uv pip install -e .` alongside `python -m venv` (with Windows path note), dropping `$ ` prompts in edited shell blocks.
    *   Replace `black`/`flake8` instructions (`L214, L217–L223`) with `nox -s format` and `nox -s lint`.
    *   Remove or update stale CircleCI claims (`L108–L111` fork setup, `L198`, `L441–L442`) so contributors know checks run locally pending `NG4`.
    *   List all 11 default `conventional-pre-commit` types (adding `ci`, `refactor`, `style`, and `revert` to the 7 already listed), repair `git commit -m` (`L352`) → `git commit -m "feat: short summary"`, fix the `fixup` description (`L372`, discards commit message), and remove the stale `"takes around 20 minutes"` claim (`L258`).
21. **[`python_version_policy.md`](./python_version_policy.md)** *(Modify — Living Policy Doc)*: Update `black==22.12.0`, `flake8`, and `blacken` references (`L52, L184, L198, L334, L359`) to pinned `ruff==0.17.6` and `nox -s format`, noting removal of the `click`/`packaging` overlap with `google-cloud-testutils`.

#### PR 3 — Complete Removal of `conda`/`conda-forge` References

22. **[`README.rst`](../../README.rst)** *(Modify — User Docs)*: Delete the `conda` install subsection (`L13–L19`) and state that PyPI (`pip install pydata-google-auth`) is the sole official distribution channel.
23. **[`docs/README.rst`](../README.rst)** *(Modify — Contributor Docs)*: Delete the `conda create` block (`L2–L8`), remove `cd pydata-google-docs/docs/source` (`L6`), and standardize instructions on `nox -s docs` noting output path `docs/source/_build/html/index.html`.
24. **[`docs/source/install.rst`](../source/install.rst)** *(Modify — User Docs)*: Remove `conda` from `L4`, delete the `Conda` subsection (`L6–L14`), repair the truncated sentence at `L18`, state that PyPI is the sole official distribution channel, drop `-U` from `L22` (`pip install pydata-google-auth`, matching `README.rst:25`), and label `Dependencies` (`L44–L51`) as direct runtime dependencies.
25. **[`docs/source/contributing.rst`](../source/contributing.rst)** *(Modify — Contributor Docs)*: Delete the `Conda` subsection (`L148–L167`) and orphaned skip-note (`L171`).
26. **[`release-procedure.md`](../../release-procedure.md)** *(Modify — Maintainer Runbook)*: Delete the post-release `conda-forge` feedstock PR bullet and sub-steps (`L32–L37`).
27. **[`testing/constraints-3.11.txt`](../../testing/constraints-3.11.txt)** *(Modify — Constraints)*: Delete the `conda-forge` mirroring comment (`L11–L12`) and trailing blank `#` line (`L13`), retaining standalone `#` lines only.
28. **[`python_version_policy.md`](./python_version_policy.md)** *(Modify — Living Policy Doc)*: Remove all `conda`/`conda-forge` references across the 15 matching baseline lines (`L13, 34, 86, 116, 133, 166, 180, 241, 243, 269, 284, 295, 330, 341, 352`), deleting full table rows at `L243` and `L330` (including `"conda users"`) and the full bullet at `L352`; at `L166` (inside the `Frozen: 2026-12-02` table), remove only `"Also mirrors explicit conda-forge runtime dep."` while preserving all four `PYSEC` advisories for `requests >= 2.33.0`.

#### PR 4 — Isolated Sphinx `9.2.0` Upgrade and Python `3.14` Tooling Alignment

*(Zero `DOCS_TARGET` or GitHub Pages changes in this PR so live Read the Docs `oauth.html` retains single-commit rollback isolation.)*

29. **[`docs/requirements-docs.txt`](../requirements-docs.txt)** *(Modify — Docs Dependencies)*: Delete the obsolete `sphinx-docfx-yaml` comment (`L1–L4`) and five Sphinx `4.x` `sphinxcontrib-*` compatibility pins (`L5–L9`, versions `1.0.2`–`2.0.1`); pin `sphinx==9.2.0` and `alabaster==1.0.0`, keeping the comment that points to `docs/requirements-docs.lock` and the `setuptools>=77.0.3` build-backend line. Then regenerate [`docs/requirements-docs.lock`](../requirements-docs.lock) with the command in its header, changing `--python-version 3.11` to `3.14`, so the upgrade lands with every docs, build, and runtime package pinned by version and SHA-256 hash.
30. **[`.readthedocs.yml`](../../.readthedocs.yml)** *(Modify — RTD Config)*: Retain `build.os: ubuntu-24.04` and the hash-pinned `build.jobs.install` steps (install `docs/requirements-docs.lock` with `--require-hashes --no-deps --only-binary :all:`, then `.` with `--no-build-isolation --no-deps --no-index`, then `pip check`); change `build.tools.python` from `"3.11"` to `"3.14"`; and set `sphinx.fail_on_warning: true`.
31. **[`docs/source/_templates/layout.html`](../source/_templates/layout.html)** *(Delete — Legacy Jinja Template)*: Delete the deprecated `css_files` override and empty `docs/source/_templates/` directory.
32. **[`docs/source/_static/style.css`](../source/_static/style.css)** *(Modify — Stylesheet)*: Delete `@import url("theme.css");` (`L1`), keeping `a.internal em {font-style: normal}`.
33. **[`docs/source/oauth.rst`](../source/oauth.rst)** *(Modify — OAuth Landing Page)*:
    *   Add a multi-line indented `.. meta::` directive (`:robots: noindex, nofollow` indented on the next line) to instruct search engines not to index `oauth.html` or follow its links.
    *   Update line 36's inline listener to `window.addEventListener("load", () => onloadoauthcode());` to avoid a `ReferenceError` if Sphinx emits `defer`/`async` on `html_js_files`. Keep `.auth-code` and `.copy` elements unchanged.
34. **[`docs/source/privacy.rst`](../source/privacy.rst)** *(Modify — Privacy Page)*: Fix `"servcies"` → `"services"` (`L44`), and replace `` :class:`pydata_google_auth.cache.READ_WRITE` class `` (`L27`, where `READ_WRITE` is a module-level instance at `cache.py:392`) with `` :data:`pydata_google_auth.cache.READ_WRITE` cache instance ``.
35. **[`docs/source/conf.py`](../source/conf.py)** *(Modify — Sphinx Config)*:
    *   Add `import pydata_google_auth`.
    *   Set `copyright = "PyData Development Team"` (`L61`) and `version = release = pydata_google_auth.__version__` (`L69–L71`).
    *   Remove empty `templates_path = ["_templates"]` (`L44`) and add `html_css_files = ["style.css"]` next to `html_js_files` (`L172–L174`).
    *   Convert `intersphinx_mapping` (`L366–L370`) to named 2-tuples: `"python": ("https://docs.python.org/3/", None)`, `"google-auth": ("https://google-auth.readthedocs.io/en/latest/", None)`, `"google-auth-oauthlib": ("https://google-auth-oauthlib.readthedocs.io/en/latest/", None)`, and set `intersphinx_timeout = 15`.
    *   Update both `"issue"` and `"pr"` `extlinks` captions (`L372–L375`) from `"GH#"` to `"GH#%s"`.
36. **[`pydata_google_auth/auth.py`](../../pydata_google_auth/auth.py)** *(Modify conditional)*: Convert repeated single-underscore external links to anonymous `__` targets only if `sphinx-build -W` reports duplicate-target warnings.
37. **[`noxfile.py`](../../noxfile.py)** *(Modify — Task Runner)*:
    *   Add `TOOL_PYTHON_VERSION = "3.14"` (keeping `DEFAULT_PYTHON_VERSION = _SORTED_PYTHON_VERSIONS[0]`, `"3.11"`).
    *   Rebind `lint`, `format`, `lint_packaging`, `cover`, and `docs` from `DEFAULT_PYTHON_VERSION` to `TOOL_PYTHON_VERSION`.
    *   In `lint()`, change `constraints-{session.python}.txt` (`L66`) to `constraints-{DEFAULT_PYTHON_VERSION}.txt` so `lower-bound-checker` continues validating `testing/constraints-3.11.txt`.
    *   In `docs()`, keep installing only `docs/requirements-docs.lock` (`--require-hashes --no-deps --only-binary :all:`) followed by `session.install("--no-build-isolation", "--no-deps", "--no-index", ".")` and `_log_and_check_env(session)`, log `sphinx-build --version`, and add minimal post-build checks verifying `oauth.html` and `_static/js/authcodescripts.js` exist and are non-empty, and `oauth.html` contains `noindex, nofollow`.
38. **[`docs/source/contributing.rst`](../source/contributing.rst)** and **[`docs/README.rst`](../README.rst)** *(Modify — Contributor Docs)*: Update Quickstart and docs build commands from `uv python install 3.11` / `unit-3.11` to `uv python install 3.14` / `unit-3.14` (noting Python `3.14` runs `lint`, `format`, `lint_packaging`, `cover`, `docs`, and `unit-3.14`, while `3.11` is additionally needed for `unit-3.11` minimum-dependency tests).
39. **[`python_version_policy.md`](./python_version_policy.md)** *(Modify — Living Policy Doc)*: Update `sphinx==4.5.0` and `.readthedocs.yml` Python `3.12`/`3.13+` compatibility notes (`L52, L237, L334, L359`) to `sphinx==9.2.0` on Python `3.14`; update the `noxfile.py` inventory row (`L234`) and add/drop checklists (`L249, L257–L258`) to track `TOOL_PYTHON_VERSION = "3.14"`.

#### PR 5 — Least-Privilege GitHub Pages Mirror Deployment

*Admin prerequisite before merging:* In GitHub repository **Settings → Pages → Build and deployment**, set **Source** to **GitHub Actions**, and confirm the `github-pages` environment deployment rule allows only `main`.

40. **[`docs/source/index.rst`](../source/index.rst)** *(Modify — Root Docs Page)*: Remove the static `.. meta:: :google-site-verification:` directive (`L33–L36`), moving conditional emission into `conf.py`.
41. **[`docs/source/intro.rst`](../source/intro.rst)** *(Modify — Intro Page)*: Note around `L29–L30` that `use_local_webserver=False` redirects to `https://pydata-google-auth.readthedocs.io/en/latest/oauth.html` to avoid domain confusion when viewing the GitHub Pages mirror.
42. **[`docs/source/conf.py`](../source/conf.py)** *(Modify — Sphinx Config)*:
    *   Re-add `import os`.
    *   Read `DOCS_TARGET = os.environ.get("DOCS_TARGET", "readthedocs")` and raise `ValueError` if `DOCS_TARGET not in {"readthedocs", "ghpages"}`.
    *   At **module scope**, set `html_baseurl = os.environ.get("READTHEDOCS_CANONICAL_URL", "https://pydata-google-auth.readthedocs.io/en/latest/")` for `"readthedocs"` and `html_baseurl = "https://pydata-google-auth.readthedocs.io/en/latest/"` for `"ghpages"`.
    *   In `setup(app)` (`html-page-context` callback), append to `context["metatags"]`: `<meta name="google-site-verification" content="9QSsa9ahOZHbdwZAwl7x-Daaj1W9AttkUOeDgzKtxBw" />` when `DOCS_TARGET == "readthedocs"` and `pagename == "index"`; append `<meta name="robots" content="noindex, follow" />` when `DOCS_TARGET == "ghpages"` and `pagename != "oauth"` (run unconditionally even when `doctree is None`). Leave `sphinx.ext.githubpages` disabled.
43. **[`noxfile.py`](../../noxfile.py)** *(Modify — Task Runner)*: In `docs()`, read `DOCS_TARGET` (default `"readthedocs"`), fail via `session.error` if not in `{"readthedocs", "ghpages"}`, pass `DOCS_TARGET` to `sphinx-build`, and assert `index.html` contains `<meta name="google-site-verification"` when `readthedocs` and omits it (while containing `noindex, follow`, and `oauth.html` omits `noindex, follow`) when `ghpages`.
44. **`.github/workflows/docs.yml`** *(Create — CI/CD Workflow)*:
    *   Triggers: `pull_request` (never `pull_request_target`) targeting `main` and `push` to `main`, both with `paths:` `[pydata_google_auth/**, pyproject.toml, docs/source/**, docs/requirements-docs.txt, docs/requirements-docs.lock, noxfile.py, .github/workflows/docs.yml]` (excluding `docs/designs/**` by omission; no `paths-ignore:`), plus `workflow_dispatch`. Do not add `merge_group`.
    *   Top-level: `permissions: {}`.
    *   `build` job: `runs-on: ubuntu-latest`, `permissions: {contents: read}`, `timeout-minutes: 10`, PR-scoped cancellation concurrency (`group: docs-build-${{ github.ref }}`, `cancel-in-progress: ${{ github.event_name == 'pull_request' }}`); `actions/checkout@df4cb1c069e1874edd31b4311f1884172cec0e10 # v6.0.3` (`persist-credentials: false`); `actions/setup-python@ece7cb06caefa5fff74198d8649806c4678c61a1 # v6.3.0` (`python-version: "3.14"`); `python -m pip install nox==2026.10.20` (falls back to `virtualenv` without requiring `uv`); run `DOCS_TARGET=ghpages nox -s docs`; conditionally (`if: github.ref == 'refs/heads/main' && (github.event_name == 'push' || github.event_name == 'workflow_dispatch')`) run `actions/upload-pages-artifact@fc324d3547104276b827a68afc52ff2a11cc49c9 # v5.0.0` with `path: docs/source/_build/html/` (default `include-hidden-files: false`; no `.nojekyll`).
    *   `deploy` job: `needs: build`, `if: github.ref == 'refs/heads/main' && (github.event_name == 'push' || github.event_name == 'workflow_dispatch')`, `runs-on: ubuntu-latest`, `timeout-minutes: 10`, `concurrency: {group: pages, cancel-in-progress: false}`, `environment: {name: github-pages, url: ${{ steps.deployment.outputs.page_url }}}`, `permissions: {pages: write, id-token: write}`, no checkout or Python install, step `id: deployment` using `actions/deploy-pages@cd2ce8fcbc39b97be8ca5fce6e763baed58fa128 # v5.0.0`.
45. **`.github/dependabot.yml`** *(Create — Dependency Updates)*:
    *   Schema: `version: 2`, single update entry with `package-ecosystem: "github-actions"`, `directory: "/"`, `schedule: {interval: "monthly"}`, `commit-message: {prefix: "ci"}`.
    *   *Rationale:* Keeps SHA-pinned GitHub Actions on scheduled security and Node.js-runtime updates using Conventional Commits titles, without partially bumping `pre-commit` out of sync with `noxfile.py`.
46. **[`docs/source/contributing.rst`](../source/contributing.rst)** *(Modify — Contributor Docs)*: Under `Testing on multiple Python versions` (or `Documenting your code`), note that `.github/workflows/docs.yml` validates and deploys the GitHub Pages mirror while unit and lint checks remain local pending `NG4`.
47. **[`python_version_policy.md`](./python_version_policy.md)** *(Modify — Living Policy Doc)*: Add `.github/workflows/docs.yml` to §5 Canonical File Inventory and the EOL Python drop checklist.
48. **[`docs/designs/README.md`](./README.md)** and **`docs/designs/tooling_modernization.md`** *(Modify — Living Design Status)*: Update `tooling_modernization.md`'s status from `Approved` to `Active` in both files once rollout completes.

### Verification Plan

*   **PR 0 (Docs and Index):** Validate relative Markdown links across `docs/designs/*.md` and `CONTRIBUTING.md` (`0` broken links, balanced fences/backticks); run `nox -s docs` (`sphinx-build -W`, exit `0`).
*   **PR 1 (Packaging and Backend-Neutral `nox`):**
    *   Before deleting `setup.py` / `MANIFEST.in`, capture a baseline `tar -tzf` (sdist), `unzip -l` (wheel), and `METADATA` dump; diff against the `pyproject.toml` build and confirm only expected PEP 621/625/639 deltas (`pydata_google_auth-<ver>.tar.gz`, `Metadata-Version: 2.4`, `Description-Content-Type: text/x-rst`, `License-Expression: BSD-3-Clause`, `License-File: LICENSE.txt`, `Author-email`, `Project-URL`, wheel `*.dist-info/licenses/LICENSE.txt`, sdist replacing `setup.py`/`MANIFEST.in` with `pyproject.toml`, and removal of legacy `License`, `Author`, `Home-page`, and the BSD license classifier).
    *   Confirm `git ls-files setup.py MANIFEST.in` is empty.
    *   Run `nox -s lint_packaging` (exit `0`, `./dist/` absent or unmodified, `twine check --strict` passes with no warnings, archive invariants pass, and re-running with `nox -r -s lint_packaging` passes with `len == 1`).
    *   Negative parity checks (revert after each): alter `[project] version` in `pyproject.toml` and confirm `nox -s lint` fails showing both values; alter one pin in `testing/constraints-3.11.txt` and confirm `nox -s lint` fails.
    *   Run `nox -s unit-3.11`, `nox -s lint`, and `nox -s lint_packaging` under **both** `--default-venv-backend=uv` and `--default-venv-backend=virtualenv` (run `unit-3.12`–`unit-3.15` and `cover` on one backend).
    *   Verify uninstalled-checkout import inside a venv holding runtime dependencies (but not `pydata-google-auth` itself): `python -c "import pydata_google_auth, pydata_google_auth.version"`. In a separate clean venv installing only the built wheel, confirm neither `setuptools` nor `six` (a dropped legacy Python 2/3 helper) is imported or installed.
    *   Run `uv pip compile --resolution=lowest --no-build --python-version <ver> pyproject.toml -o <temp-dir>/lowest-<ver>.txt` for `3.11` and `3.15` (with no `.egg-info/` directory present), followed by `uvx pip-audit --no-deps --disable-pip --strict --aliases --desc -r <temp-dir>/lowest-<ver>.txt` (`0` advisories).
*   **PR 2 (`ruff` and `pre-commit` Clean Break):**
    *   Confirm `git ls-files .flake8` is empty and `git check-ignore -v .venv/ venv/ .ruff_cache/` matches `.gitignore` for all three paths.
    *   Run `nox -s lint` (exit `0`), `nox -s format` (idempotent, empty `git diff`), and `nox -s unit-3.11` (35/35 pass). Confirm `RUFF_VERSION` in `noxfile.py` matches `# v0.17.6` in `.pre-commit-config.yaml`.
    *   Run `pre-commit run --all-files` (exit `0`, no deprecated `id: ruff` warning). Run `pre-commit install` and test `.git/hooks/commit-msg` non-destructively against temporary message files containing `"bad message"` (rejected) and `"feat: sample"` (accepted).
*   **PR 3 (`conda` Removal):** Run `git grep -i conda -- ':!docs/designs/tooling_modernization.md'` (exits `1`, zero matches); run `nox -s lint` (checks edited `testing/constraints-3.11.txt`), `nox -s lint_packaging` (`twine check --strict` on `README.rst`), and `nox -s docs` (`-W`).
*   **PR 4 (Sphinx `9.2.0` and Python `3.14` Tooling):**
    *   Run `nox -s lint`, `nox -s lint_packaging`, `nox -s unit-3.14 cover`, and `nox -s docs` on Python `3.14` (exit `0` under `-W`, post-build assertions pass).
    *   Re-run the command in the header of `docs/requirements-docs.lock` and confirm `git diff` stays empty (the committed lockfile matches `docs/requirements-docs.txt` and `pyproject.toml`), and confirm `nox -s docs` installs it with `--require-hashes` under both `--default-venv-backend=uv` and `--default-venv-backend=virtualenv`.
    *   Serve `docs/source/_build/html/` via `python -m http.server` over `http://localhost` (secure context required for `navigator.clipboard.writeText`): load `/oauth.html?code=TEST_CODE_123`, verify `.auth-code` displays `TEST_CODE_123`, clicking `Copy` copies it and flashes `"Verification Code Copied"`, no console errors, and no `theme.css` 404s. Verify `changelog.html` renders `GH#99` and `<title>` shows `1.9.1` (from `pydata_google_auth/version.py`).
    *   Confirm Read the Docs PR previews are enabled in RTD project settings and inspect the preview before merge; after merge, verify live `https://pydata-google-auth.readthedocs.io/en/latest/oauth.html?code=TEST` and root `google-site-verification` meta tag.
*   **PR 5 (GitHub Pages Mirror Deployment):**
    *   Run `nox -s lint`, `nox -s docs` (`DOCS_TARGET=readthedocs`), and `DOCS_TARGET=ghpages nox -s docs` locally (confirm `search.html` carries `noindex, follow`, `oauth.html` has exactly one `<meta name="robots">` with `noindex, nofollow`, and `DOCS_TARGET=invalid nox -s docs` fails fast).
    *   Confirm `.github/workflows/docs.yml` `build` job passes on the PR (and `deploy` is skipped on PR).
    *   After merge to `main`, confirm `build` and `deploy` succeed. Fetch live `https://pydata.github.io/pydata-google-auth/`: verify HTTP `200`, `_static/alabaster.css` and `_static/js/authcodescripts.js` return HTTP `200`, `<link rel="canonical">` points to `https://pydata-google-auth.readthedocs.io/en/latest/index.html`, `<meta name="robots" content="noindex, follow">` is present, `google-site-verification` is absent, `oauth.html?code=TEST` renders with `noindex, nofollow`, and Read the Docs `en/latest/oauth.html` remains unaffected.
*   **Test Coverage Requirement:** Retain existing `nox -s cover` threshold (`--fail-under=60`; `83%` at `2026-12-03` baseline).
*   **Workspace Cleanup:** Remove temporary `.coverage`, `unit_*_sponge_log.xml`, `system_*_sponge_log.xml` (JUnit test reports written by `noxfile.py`), `docs/source/_build/`, `dist/`, `build/`, and `*.egg-info/` after local runs; confirm `git status` contains only allowlisted files in each PR.
