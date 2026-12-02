# Python Version Support Policy and Minimum Dependency Testing

*   **Author:** Tim Swena
*   **Status:** Draft
*   **Date:** 2026-12-02
*   **Document Type:** Living policy, design, and maintainer runbook *(update in the same PR whenever policy, `nox` sessions, or constraint conventions change)*
*   **Baseline Commit:** `8db3f4c` on branch `py-3.11` *(adds initial draft on top of merge commit `d6b8a7f` from `origin/main` and branch commit `c0ec8aa`)*

--------------------------------------------------------------------------------

## Overview

`pydata-google-auth` is an authentication helper library (six runtime modules plus `version.py` under `pydata_google_auth/`) published on PyPI and mirrored to [`conda-forge/pydata-google-auth-feedstock`](https://github.com/conda-forge/pydata-google-auth-feedstock/). This living document is both the design record and standing maintainer runbook for:

1.  **Supported Python versions:** Following the [Google Cloud Supported Python Versions policy](https://docs.cloud.google.com/python/docs/supported-python-versions) (which delegates its active and maintenance version list to the [CPython Release Schedule](https://devguide.python.org/versions/#supported-versions)) rather than Scientific Python [SPEC 0](https://scientific-python.org/specs/spec-0000/), preserving CPython's five-year support window for downstream libraries such as `bigframes`.
2.  **Minimum dependency floors and CVE audits:** Declaring every direct runtime import in [`setup.py`](../../setup.py) without speculative upper bounds, adding annotated transitive CVE overrides when needed to clear reported advisories under lowest-version resolution, and running periodic isolated `pip-audit` checks with `uv`.
3.  **Lower-bound parity checking:** Enforcing parity between `setup.py` lower bounds and `testing/constraints-<min>.txt` inside `nox -s lint` via `google-cloud-testutils` (`lower-bound-checker`), while keeping empty placeholder constraint files for non-minimum supported Python versions.

External version tables are not copied here; `setup.py` is the authoritative source of currently supported Python versions and dependency bounds.

## The Problem

Prior to this document, `pydata-google-auth` had no written policy or checklist governing Python version drops, new Python additions, minimum dependency floors, or lower-bound verification. Updating branch `py-3.11` for Python `3.11+` exposed five gaps:

1.  **Ambiguous support window:** PyData contributors often expect SPEC 0's 36-month drop schedule, while downstream Google Cloud consumers such as `bigframes` rely on CPython's full five-year security-support lifecycle.
2.  **Silent drift between `setup.py` and test constraints:** [`noxfile.py`](../../noxfile.py) passes `-c testing/constraints-{session.python}.txt` unconditionally, but nothing checks that `testing/constraints-<min>.txt` matches `INSTALL_REQUIRES` in `setup.py`. When a floor changes or `<min>` moves without updating the matching constraints file, `nox` passes while silently testing latest releases.
3.  **Outdated, vulnerable lower bounds:** Before bumping floors, `setup.py` declared `google-auth >=1.25.0, <3.0dev` (February 2021) and `google-auth-oauthlib >=0.4.0` (June 2019), pinned as `==` constraints in [`testing/constraints-3.11.txt`](../../testing/constraints-3.11.txt). `google-auth==1.25.0` lacks the `[requests]` extra (only `aiohttp` exists in `1.25.0`; `[requests]` was added in `2.16.0`), declares `setuptools>=40.3.0`, pulls `six` and pure-Python `rsa`, and caps `cachetools<5.0`. Auditing that lowest resolvable baseline on `2026-12-02` reported **64 known vulnerabilities across 8 packages**. The `<3.0dev` cap also blocks future compatible `google-auth` major releases.
4.  **Undeclared direct imports and implicit import order:** [`pydata_google_auth/auth.py`](../../pydata_google_auth/auth.py) directly imports `oauthlib.oauth2.rfc6749.errors` and `google.auth.transport.requests`, yet neither `oauthlib` nor the `google-auth[requests]` extra is declared in `setup.py`. [`pydata_google_auth/cache.py`](../../pydata_google_auth/cache.py) uses `google.auth.transport.requests.Request()` and `google.auth.exceptions.RefreshError` without importing either submodule, relying on `__init__.py` importing `auth.py` first.
5.  **False negatives when scanning constrained installs for CVEs:** Installing with `-c testing/constraints-<min>.txt` floats unpinned transitive packages to their latest PyPI releases, hiding vulnerabilities in older transitive versions permitted by `setup.py`. Conversely, declaring the entire transitive closure in `INSTALL_REQUIRES` couples package metadata to every upstream internal.

## Goals

*   **G1 — Authoritative version policy:** Document Google Cloud's policy alignment (and why SPEC 0 is excluded) with non-binding, best-effort triggers for adding and dropping Python versions.
*   **G2 — Repeatable maintainer runbook:** List every file, prerequisite, and local verification command needed to add a Python version, drop an end-of-life (EOL) Python version, or audit and raise minimum dependency bounds, including post-release `conda-forge` mirroring.
*   **G3 — Complete direct dependency metadata:** Declare all three direct third-party imports in `setup.py` (`google-auth[requests]`, `google-auth-oauthlib`, and `oauthlib`, leaving `google.colab` optional), add missing explicit submodule imports in `cache.py`, remove the dead `_OOB_REDIRECT_URI` fallback in `auth.py` broken by `google-auth-oauthlib >= 1.0.0`, and drop `<3.0dev` on `google-auth`.
*   **G4 — Zero-CVE lowest-resolved floors:** Apply the `2026-12-02` `pip-audit` pass so the lowest resolvable Python `3.11+` runtime graph stops pulling `setuptools` or `six` and clears reported vulnerabilities (`0` known advisories), using annotated transitive CVE overrides in `INSTALL_REQUIRES` where parent floors are not yet high enough.
*   **G5 — Automated lower-bound parity in `nox`:** Reuse `google-cloud-testutils` (`lower-bound-checker`) inside `nox -s lint` to check `setup.py` lower bounds against `testing/constraints-<min>.txt`, retain empty per-version placeholder files (`testing/constraints-<other>.txt`), and log installed packages (`pip list` / `pip check`) in unit sessions.
*   **G6 — Discoverable living documentation:** Keep one living document under `docs/designs/` (outside `docs/source/` and omitted from [`MANIFEST.in`](../../MANIFEST.in) so Sphinx `-W` builds and PyPI sdists are unaffected), linked from [`CONTRIBUTING.md`](../../CONTRIBUTING.md), [`release-procedure.md`](../../release-procedure.md), and [`docs/source/contributing.rst`](../source/contributing.rst), paired with a short user-facing support note in [`docs/source/install.rst`](../source/install.rst).

## Non-Goals

*   **NG1 — CI/CD migration:** CircleCI ([`.circleci/config.yml`](../../.circleci/config.yml)) uses the deprecated `thekevjames/nox` Docker image, is treated as legacy/non-blocking, and will be replaced in a separate CI/CD migration. Maintainers run `nox` locally in the interim.
*   **NG2 — Release automation (`release-please`):** Package versioning already migrated from `versioneer` to [`pydata_google_auth/version.py`](../../pydata_google_auth/version.py) on `origin/main` (merged in `d6b8a7f`). Automating version bumps and changelogs via `release-please` is separate work.
*   **NG3 — SPEC 0 or binding deprecation SLAs:** No 36-month drop window, formal deprecation-warning period, or fixed calendar SLA.
*   **NG4 — EOL backports or multi-release splits:** Python `3.9` (EOL `2025-10-31`) and `3.10` (EOL `2026-10-01`) receive no `1.9.2` backport of commit `d74cb65` (`0600` credential-file permissions). The upcoming `1.10.0` release ships Python `3.11+` support, `d74cb65`, and updated CVE floors together in one release rather than splitting into two releases.
*   **NG5 — Full transitive closure or automated override expiry:** Unconditionally listing every transitive package in `INSTALL_REQUIRES` is excluded, as is splitting `INSTALL_REQUIRES` for automated override-expiry diffing; maintainers prune obsolete CVE overrides manually during periodic audits.
*   **NG6 — Speculative upper bounds:** Default `<next-major` caps are excluded unless a verified incompatibility requires one.
*   **NG7 — Blocking PR builds on `pip-audit`:** `pip-audit` runs periodically (version bumps, dependency edits, pre-release checks, or on demand), never as a blocking gate on unrelated PRs.
*   **NG8 — Deleting per-version placeholder files:** Empty `testing/constraints-<other>.txt` placeholders stay committed for supported non-minimum Python versions.
*   **NG9 — Splitting immutable ADRs from a separate runbook (or single-file `docs/designs/README.md`):** This directory currently holds one living file; defer adding a `docs/designs/README.md` index until a second design document is created.
*   **NG10 — Pre-release or free-threaded CPython builds:** Alphas, betas, release candidates, unreleased CPython `main`, and free-threaded (`t`) builds are excluded unless adopted later.
*   **NG11 — Unrelated one-time cleanups, doc overhauls, public API removals, and tool upgrades:** Unrelated dead files/config (`.stickler.yml`, `setup.cfg`, `requirements.txt`, `requirements-dev.txt`, `ci/requirements-conda.txt`, `recommonmark`), `synthtool` leftovers in `noxfile.py`, `setup.py` `test_suite` / `encoding="utf-8"`, Python 2 `# -*- coding: utf-8 -*-` headers and `IOError`/`socket.error` renames, URL fixes, and the `1.9.1` changelog backfill are handled in a separate `chore:` PR (outside this policy doc). Modernizing `contributing.rst`, removing `auth_local_webserver`, migrating to `pyproject.toml`, upgrading `black==22.12.0` / `sphinx==4.5.0`, and replacing `python setup.py sdist bdist_wheel` in `release-procedure.md` are also separate PRs.

## Open Questions

None.

## Critical User Journeys (CUJs)

### CUJ 1: Dropping an EOL Python Version

*   **Given:** A Python minor version (`<old>`) reaches EOL under the [Google Cloud Supported Python Versions policy](https://docs.cloud.google.com/python/docs/supported-python-versions) (`devguide.python.org`), leaving `<new-min>` as the lowest supported version, with target interpreters installed locally.
*   **When:** The maintainer executes the drop checklist ([§5](#cross-check-checklist-living-runbook-summary)): updates `python_requires` and classifiers in `setup.py`, updates `UNIT_TEST_PYTHON_VERSIONS` in `noxfile.py` (which derives `DEFAULT_PYTHON_VERSION` and `SYSTEM_TEST_PYTHON_VERSIONS`), updates `build.tools.python` in [`.readthedocs.yml`](../../.readthedocs.yml) if needed, deletes `testing/constraints-<old>.txt`, populates and audits `testing/constraints-<new-min>.txt`, removes version-guard code for `<old>`, updates [`docs/source/changelog.rst`](../source/changelog.rst), and runs local checks.
*   **Then:** `nox -s lint` passes parity against `testing/constraints-<new-min>.txt`, `nox -s unit-<new-min>` passes unit tests with `pip list` and `pip check` logged, the separate clean-venv wheel check verifies runtime imports without `setuptools`, `nox -s docs` exits `0` under `-W`, and `Requires-Python` keeps `<old>` environments on the last un-yanked compatible release.

### CUJ 2: Adding a Newly Released Python Version

*   **Given:** A GA CPython `X.Y` release series (`<new>`, starting at `X.Y.0`) with the GIL enabled is published, direct runtime dependencies and binary wheels are installable on `<new>`, and `python<new>` is available locally.
*   **When:** The maintainer adds `<new>` to `setup.py` classifiers and `UNIT_TEST_PYTHON_VERSIONS` in `noxfile.py`, creates an empty `testing/constraints-<new>.txt` placeholder, runs `uv pip compile --resolution=lowest --no-build --python-version <new> setup.py` and tests against the compiled lowest graph (plus `pip-audit`), runs `nox -s unit-<new>`, `nox -s lint`, and `nox -s docs`, and updates `changelog.rst`.
*   **Then:** The package installs without falling back to source builds, passes unit tests under both minimum and latest compatible dependencies on `<new>`, and `testing/constraints-<new>.txt` exists so unconditional `-c` succeeds.

### CUJ 3: Running a Periodic Minimum-Dependency CVE Audit

*   **Given:** A maintainer is adding/dropping a Python version, changing runtime dependencies, preparing a release, or running a periodic security check with `uv`/`uvx` and network access available locally.
*   **When:** The maintainer compiles the lowest runtime-only dependency graph for `<min>` and `<max>` using `uv pip compile --resolution=lowest --no-build` into a temporary file, then scans each file with isolated `uvx pip-audit --no-deps --disable-pip --strict --aliases`.
*   **Then:** Known advisories in direct or unpinned transitive lower bounds surface without dev-tool distortion. The maintainer resolves each advisory by raising the parent direct dependency floor first, adding an annotated entry under `# Transitive CVE overrides` in `setup.py` (mirrored in `testing/constraints-<min>.txt`), or recording a `--ignore-vuln` waiver with review trigger when no fix exists.

### CUJ 4: Catching Lower-Bound Constraint Drift Locally

*   **Given:** A maintainer raises a `>=` floor or adds a direct dependency / CVE override in `setup.py` without making the matching edit in `testing/constraints-<min>.txt`.
*   **When:** The maintainer runs `nox -s lint`.
*   **Then:** `lower-bound-checker` exits non-zero and prints the missing or mismatched package pins for `testing/constraints-<min>.txt`. *(Extra/stale pins left after removing an override are not flagged because `lower-bound-checker` uses `.issuperset()`; remove them manually.)*

### CUJ 5: Installing on Supported vs. EOL Downstream Environments

*   **Given:** A new wheel and sdist are published to PyPI and mirrored asynchronously to `conda-forge/pydata-google-auth-feedstock`.
*   **When:** A downstream user installs `pydata-google-auth` on a supported Python `>= <min>` environment (including a fresh Python venv without `setuptools`) or on an EOL Python `< <min>` environment.
*   **Then:** On supported Python, installation succeeds without `setuptools`, installs all required runtime packages, and imposes no `<next-major` cap on `google-auth` from `pydata-google-auth`. On EOL Python, `pip` honors `Requires-Python` and retains the last compatible un-yanked release (`1.9.1` for Python `3.9`/`3.10`).

## Technical Plan (Architecture)

[`setup.py`](../../setup.py) is the repository's canonical metadata source. Three local maintainer workflows consume it independently: local parity checking via `nox -s lint`, constrained and latest-version unit tests via `nox -s unit-<ver>`, and periodic network-connected CVE audits via `uv` + `pip-audit`. CircleCI currently defines legacy `unit-<ver>` and `lint` jobs on deprecated `thekevjames/nox` (`NG1`).

```mermaid
flowchart LR
    GCP["Google Cloud Policy"] --> Policy["docs/designs/python_version_policy.md"]
    CPy["CPython devguide (EOL table)"] --> GCP
    SPEC["SPEC 0 (not used)"] -.-> Policy
    Policy -. Governs .-> Setup

    Setup["setup.py (INSTALL_REQUIRES, python_requires, classifiers)"] --> DistMeta["Installed dist metadata (importlib.metadata)"]

    Constraints["testing/constraints-min.txt (exact == pins)"] --> Lint["nox -s lint (lower-bound-checker)"]
    DistMeta --> Lint

    Constraints --> UnitMin["nox -s unit-min (pip -c, pip list, pip check)"]
    Placeholders["testing/constraints-other.txt (empty placeholders)"] --> UnitLatest["nox -s unit-other (latest deps)"]
    Setup --> UnitMin
    Setup --> UnitLatest

    Setup --> UV["Periodic: uv pip compile --resolution=lowest"]
    UV --> Audit["Isolated uvx pip-audit (runtime deps only)"]
    UV -. Add/drop runtime check .-> LowestTest["Ephemeral venv unit test (min & max)"]
    Audit -. Bump parent or add CVE override .-> Setup

    Setup --> Dist["Build sdist and wheel for PyPI and conda-forge"]
    Lint -. Legacy non-blocking .-> CI["CircleCI (thekevjames/nox, slated for migration)"]
    UnitMin -. Legacy non-blocking .-> CI
```

### 1. Python Version Lifecycle Policy

*   **Policy authority and carve-outs:** `pydata-google-auth` follows the [Google Cloud Supported Python Versions policy](https://docs.cloud.google.com/python/docs/supported-python-versions). That page publishes no standalone version table; it tracks active and maintenance Python versions defined by [`devguide.python.org/versions/#supported-versions`](https://devguide.python.org/versions/#supported-versions) (CPython's five-year release cycle). If Google Cloud publishes an explicit exception or override, Google Cloud's policy governs. Two narrow exclusions apply relative to that page: unreleased CPython `main` / pre-releases (`NG10`) and legacy EOL security backports (`NG4`) are excluded.
*   **Why SPEC 0 is not used:** [SPEC 0](https://scientific-python.org/specs/spec-0000/) drops Python minor versions 36 months after initial release (~2 years before CPython EOL), which would prematurely break downstream Google Cloud consumers such as `bigframes` (BigQuery DataFrames).
*   **Cadence and target builds:** Best-effort "as soon as possible" updates with no binding SLA. Target builds are GA CPython `X.Y` release series (starting at `X.Y.0`) with the GIL enabled.

| Operation | Trigger Gate | Preconditions | SemVer / Commit / Changelog Rule |
| :--- | :--- | :--- | :--- |
| **Drop EOL Python (`<old>`)** | `<old>` exits active/maintenance support per Google Cloud policy / `devguide.python.org`. | `<new-min>` passes `nox -s unit-<new-min>`, `lint`, `docs`, and clean-venv check; obsolete overrides and version guards pruned. Never yank last release for `<old>`. | `feat:` minor bump (`1.X.0`), **not** a breaking change *(Google Cloud Python client-library release convention; historical `1.9.0` predated this rule)*. |
| **Add new Python (`<new>`)** | CPython `<new>.0` GA is published *(no need to wait if upstream wheels exist)*. | Direct dependencies and binary wheels for compiled transitives resolve on `<new>`; `python<new>` passes lowest-graph and latest unit checks. | `feat:` minor bump (`1.X.0`) with entry in `docs/source/changelog.rst`. |
| **Raise dependency floor** | Periodic `pip-audit` reports an advisory, or Python update requires a newer floor. | Verified installable at new floor on `<min>` and `<max>`; `nox -s lint` and `nox -s unit-<min>` pass. | `feat:` minor bump (`1.X.0`), **not** a breaking change; record raised floors, advisory IDs, or pruned overrides in `docs/source/changelog.rst`. |

*   **Definition of "installable":** (1) Present on PyPI (`conda-forge` alignment is post-release and non-blocking), (2) binary wheels available on the maintainer's host platform for compiled transitives (avoiding unexpected C/Rust source builds), and (3) `nox -s unit-<min>` passes with `python -m pip check` exiting `0`, plus runtime import verification in a clean venv without `setuptools`.
*   **Cleanup scope during Python drops:**
    *   *Included:* `sys.version_info` branches for dropped versions, `python_version`-gated backports, `try/except ImportError` fallbacks for stdlib modules present in `<new-min>`, dead code broken by bumped minimums, and obsolete compatibility idioms.
    *   *Excluded:* Removing deprecated public API parameters (e.g., `auth_local_webserver`).

### 2. Dependency Declarations, Transitive CVE Overrides, and Upper Bounds

#### Direct Runtime Import Inventory

Scanning all seven hand-written modules under `pydata_google_auth/` (six runtime modules plus `version.py`) confirms **three** direct third-party runtime imports plus one optional import (`google.colab` — Google Colaboratory notebook auth). Zero modules execute `import requests`; HTTP transport goes through `google.auth.transport.requests`, which is covered by the `google-auth[requests]` extra.

| Package in `INSTALL_REQUIRES` | Imported Modules in `pydata_google_auth/` | Role |
| :--- | :--- | :--- |
| `google-auth[requests]` | `google.auth`, `google.auth.exceptions`, `google.oauth2.credentials`, `google.oauth2.service_account`, `google.auth.transport.requests` (`auth.py`, `cache.py`) | Direct dependency; extra inherits transport deps automatically. |
| `google-auth-oauthlib` | `google_auth_oauthlib.flow` (`auth.py`) | Direct dependency (`>= 1.0.0` removes deprecated OOB `_OOB_REDIRECT_URI`). |
| `oauthlib` | `oauthlib.oauth2.rfc6749.errors` (`auth.py`) | Direct dependency. |
| `google.colab` *(undeclared)* | `google.colab.auth` inside `try/except ImportError` (`auth.py`) | Optional runtime integration. |

`pydata_google_auth/cache.py` must also explicitly import `google.auth.exceptions` and `google.auth.transport.requests` at top level instead of relying on `__init__.py` importing `auth.py` first.

#### Adopted Initial Audit Baseline Snapshot (Frozen: `2026-12-02`)

Pre-bump resolution (`google-auth==1.25.0`, `google-auth-oauthlib==0.4.0`, plus transitively resolved `requests==2.20.0` and `oauthlib==3.0.0`) reported **64 known vulnerabilities across 8 packages** (`certifi`, `idna`, `oauthlib`, `pyasn1`, `requests`, `rsa`, `setuptools`, `urllib3`).

Key upstream milestones: `google-auth` dropped `setuptools` (`2.4.0`), added `extra == "requests"` (`2.16.0`, `2023-01-09`), dropped `six` (`2.23.0`), dropped `cachetools` (`2.47.0`), and removed pure-Python `rsa` requiring `cryptography` (`2.49.1`, `2026-03-12`). `google-auth-oauthlib` `0.4.0`–`0.4.5` crash with `ModuleNotFoundError: No module named 'six'` once `google-auth` drops `six`; `0.4.6` (`2021-09-01`) removed `six`, and **`1.0.0` (`2023-02-07`)** is the first `1.x` release (lists the Python `3.11` classifier, removes deprecated OOB `run_console`/`_OOB_REDIRECT_URI`, requires `google-auth >= 2.15.0` without `<3.0.0`, and retains `requests-oauthlib >= 0.7.0`, unchanged through `1.5.0`).

Verified on `2026-12-02` with `uv pip compile --resolution=lowest --no-build` (14 packages; `346 ms` on Python `3.11`, `4 ms` on `3.15`) and `uvx pip-audit --no-deps --disable-pip --strict --aliases` (`No known vulnerabilities found` on both Python `3.11` and `3.15`; zero `python_version` markers):

| Category | Specifier in `setup.py` | Pin in `testing/constraints-3.11.txt` | Release Date | Parent / Rationale & Advisory IDs |
| :--- | :--- | :--- | :--- | :--- |
| Direct | `google-auth[requests] >= 2.49.1` | `google-auth==2.49.1` | `2026-03-12` | Removes `rsa` (`setuptools`, `six`, `cachetools` already removed); provides `[requests]`. `<3.0dev` cap removed. |
| Direct | `google-auth-oauthlib >= 1.0.0` | `google-auth-oauthlib==1.0.0` | `2023-02-07` | First `1.x` release; removes `six` and deprecated OOB flow (`_OOB_REDIRECT_URI`). |
| Direct | `oauthlib >= 4.0.1` | `oauthlib==4.0.1` | `2026-10-31` | Direct import (`auth.py`); fixes `PYSEC-2026-4114` (`4.0.0`), `CVE-2026-49272` (`4.0.1`). |
| Transitive CVE override | `requests >= 2.33.0` | `requests==2.33.0` | `2026-03-25` | Parent: `google-auth[requests]` (`>=2.30.0`). Fixes `PYSEC-2023-74`, `PYSEC-2026-1872`, `PYSEC-2026-1873`, `PYSEC-2026-2275`. Also mirrors explicit `conda-forge` runtime dep. |
| Transitive CVE override | `certifi >= 2026.10.18` | `certifi==2026.10.18` | `2026-10-18` | Parent: `requests`. Fixes `PYSEC-2023-135`, `PYSEC-2024-230`, `PYSEC-2026-4320`. |
| Transitive CVE override | `cryptography >= 50.0.0` | `cryptography==50.0.0` | `2026-07-31` | Parent: `google-auth`. Fixes `PYSEC-2026-3552` (and 16 earlier advisories on `38.0.3`–`49.0.0`). |
| Transitive CVE override | `idna >= 3.15` | `idna==3.15` | `2026-05-12` | Parent: `requests`. Fixes `PYSEC-2024-60`, `PYSEC-2026-215`. |
| Transitive CVE override | `pyasn1 >= 0.6.5` | `pyasn1==0.6.5` | `2026-10-27` | Parent: `google-auth` (via `pyasn1-modules`). Fixes `PYSEC-2026-2263`, `PYSEC-2026-3455`–`3457`, `CVE-2026-119194`–`119197`. |
| Transitive CVE override | `urllib3 >= 2.8.0` | `urllib3==2.8.0` | `2026-09-15` | Parent: `requests`. Fixes `PYSEC-2026-4177` (and 10 earlier advisories). |

Unpinned transitives resolved with zero advisories on `2026-12-02`: `cffi==2.0.0` (`3.11`) / `2.1.0` (`3.15`), `charset-normalizer==2.0.0`, `pyasn1-modules==0.4.0`, `pycparser==2.20`, and `requests-oauthlib==0.7.0` *(note: `requests-oauthlib==0.7.0` emits an invalid escape sequence warning in `oauth1_session.py`, which becomes `SyntaxWarning` on Python `3.12+` and fails under `-W error`)*. Runtime unit-test verification against `google-auth-oauthlib==1.0.0` is executed in the Verification Plan below.

#### Standing Rules for Upper Bounds, Transitive Overrides, and Markers

*   **Upper bounds:** Omit speculative `<next-major` / `<=` caps. Add an upper cap only for a verified incompatibility, paired with a comment linking the upstream issue and removal condition. *(Note: `google-auth-oauthlib` `1.5.0` currently imposes its own `google-auth < 3.0.0` cap upstream; dropping `<3.0dev` here avoids double-locking `pydata-google-auth` once upstream lifts it.)*
*   **Transitive CVE overrides:** Raise parent direct dependency floors first. When upstream has not raised its floor, place the transitive package under `# Transitive CVE overrides` inside `INSTALL_REQUIRES` with a standalone `#` comment citing advisory IDs (`PYSEC`/`CVE`/`GHSA`), parent dependency, and removal condition (*remove if parent requires `>= X` or drops the package*). **Expect overrides to be long-lived:** conservative upstreams (`requests`, `google-auth`) rarely bump minimum bounds for routine advisories. Re-check and prune obsolete overrides manually in both `setup.py` and `testing/constraints-<min>.txt` during periodic audits (no automated expiry script per `NG5`).
*   **Inline comment discipline:** Keep inline headers in `setup.py` and `testing/constraints-<min>.txt` to a 1–2 line pointer to this document (plus the immediate `lower-bound-checker` syntax notes inside `testing/constraints-<min>.txt`) rather than duplicating multi-point rulebooks across files.
*   **PEP 508 markers (future exception):** Zero `python_version` markers exist today. If a future bump produces incompatible minimum bounds across supported Python versions, add `; python_version ...` markers in `setup.py` and revisit `lower-bound-checker` (see [§3](#3-lower-bound-parity-checking-and-nox-sessions)) plus `conda-forge` `noarch: python` selectors.

### 3. Lower-Bound Parity Checking and `nox` Sessions

*   **Parity check in `nox -s lint`:** Install `google-cloud-testutils>=1.7.1` alongside `flake8` and `BLACK_VERSION`, install package metadata with `session.install("--no-deps", "-e", ".")`, and run:
    ```bash
    lower-bound-checker check --package-name pydata-google-auth \
        --constraints-file testing/constraints-<min>.txt
    ```
    In `noxfile.py`, define `UNIT_TEST_PYTHON_VERSIONS` as the single version list and derive `DEFAULT_PYTHON_VERSION = min(...)` (sorted by integer version tuple) and `SYSTEM_TEST_PYTHON_VERSIONS = [DEFAULT_PYTHON_VERSION, max(...)]`. Because `lint` runs on `DEFAULT_PYTHON_VERSION`, reuse `CURRENT_DIRECTORY / "testing" / f"constraints-{session.python}.txt"`.
*   **`google-cloud-testutils 1.7.1` contract notes:**
    *   Omit extras (`[requests]`) in constraint files (`pip -c` forbids extras; `lower-bound-checker` strips them when reading `Requires-Dist`).
    *   Use standalone `#` comment lines *above* pins only (inline `#` comments raise `InvalidRequirement`).
    *   Use identical canonical lowercase hyphenated names in both `setup.py` and `testing/constraints-<min>.txt` (raw string match).
    *   Do not run `lower-bound-checker update` (it overwrites the file and strips comments).
    *   **Superset semantics:** `.issuperset()` ignores extra pins, so manually delete stale pins in `testing/constraints-<min>.txt` when removing an override from `setup.py`.
    *   **Unsupported syntax (future migration trigger):** `lower-bound-checker` accepts only unconditional `==`, `>=`, and `>=, <` (2 clauses max) and ignores markers. If a future update requires a `python_version` marker or any unsupported specifier (`!=`, `<=`, `~=`, `>`, or 3+ clauses), either contribute marker support upstream to `google-cloud-testutils` or replace the call with a small `importlib.metadata` + `packaging` check.
*   **Per-version placeholder files and observability:** Retain empty `testing/constraints-<other>.txt` files (`NG8`) so unconditional `-c` fails fast if a new version's file is forgotten. In `default(session)` (the helper backing `unit-<ver>`), run `python -m pip list` and `python -m pip check` right after installing `-e .`.
*   **Default `nox` sessions:** Remove `"blacken"` (mutates files) and `"system"` (requires interactive OAuth credentials) from default `nox.options.sessions` so both remain invocable explicitly (`nox -s blacken`, `nox -s system`) without trapping bare `nox`. Note that coverage threshold `--fail-under=60` is enforced by `cover` (the coverage-reporting session), not by `unit-<ver>` (which passes `--cov-fail-under=0`).

### 4. Periodic Minimum-Dependency CVE Audit (`uv` + `pip-audit`)

Run periodically (non-blocking) during Python adds/drops, dependency edits, pre-release checks, or on-demand security sweeps — for **both `<min>` and `<max>`** Python (catching upstream `Requires-Python` splits such as `cffi==2.0.0` on `3.11` vs. `2.1.0` on `3.15`):

```bash
# Stage 1: Resolve lowest runtime-only binary-wheel graph (no test/lint/doc tools)
uv pip compile --resolution=lowest --no-build --python-version <ver> setup.py \
    -o <temp-dir>/lowest-<ver>.txt

# Stage 2: Isolated vulnerability scan (default PyPI advisory DB; also supports -s osv)
uvx pip-audit -r <temp-dir>/lowest-<ver>.txt --no-deps --disable-pip --strict --aliases --desc

# Stage 3 (on Python add/drop or floor bumps): Run unit tests against the compiled lowest graph
uv venv --python <ver> --no-seed <temp-dir>/venv-<ver>
uv pip install --python <temp-dir>/venv-<ver>/bin/python --no-deps -r <temp-dir>/lowest-<ver>.txt -e .
uv pip install --python <temp-dir>/venv-<ver>/bin/python -c <temp-dir>/lowest-<ver>.txt pytest pyfakefs
<temp-dir>/venv-<ver>/bin/python -m pytest tests/unit
```

*Limitations:* `--no-build` evaluates only host-platform binary wheels (avoiding unbuildable legacy source tarballs, though skipping sdist-only pure-Python releases). Lowest-resolution scans audit only floor versions (not intermediate releases between floor and latest), and `pip-audit` does not scan bundled native libraries such as OpenSSL inside `cryptography` wheels. Published PyPI wheels are immutable and fresh `pip install` already selects latest compatible releases; application lockfiles remain responsible for runtime CVE remediation. *(OSV = Open Source Vulnerabilities.)*

*Triage flow:* (1) Raise the parent direct dependency floor if upstream already includes the fix; (2) otherwise add an annotated entry under `# Transitive CVE overrides` in `setup.py` and mirror `==` in `testing/constraints-<min>.txt`; (3) if no upstream fix exists or the code path is verified unreachable, pass `--ignore-vuln <ID>` and record a 5-field waiver comment (`ID`, `Package==Version`, `Justification`, `Date Added`, `Review Trigger`) in `testing/constraints-<min>.txt`. *(Zero waivers currently needed.)*

### 5. Canonical File Inventory and Living Runbook

Use **relative Markdown paths** in GitHub-rendered `.md` files and **full `https://github.com/pydata/pydata-google-auth/blob/main/...` URLs** in Sphinx `.rst` files (so links do not 404 on Read the Docs).

| File | Controls | Updated When | Verification |
| :--- | :--- | :--- | :--- |
| [`setup.py`](../../setup.py) | `python_requires`, classifiers, `INSTALL_REQUIRES` | Python add/drop; floor or override edit | `nox -s lint`, `nox -s unit-<min>`, build check |
| [`noxfile.py`](../../noxfile.py) | `UNIT_TEST_PYTHON_VERSIONS` *(derives `DEFAULT_PYTHON_VERSION` & `SYSTEM_TEST_PYTHON_VERSIONS`)*, `lint` parity check | Python add/drop; checker changes | `nox -s lint`, `nox -s unit-<ver>` |
| `testing/constraints-<min>.txt` | Exact `==` lower-bound pins (standalone `#` comments; no extras) | Python drop; floor or override edit | `nox -s lint`, `nox -s unit-<min>` |
| `testing/constraints-<other>.txt` | Empty placeholders for non-minimum supported Pythons | Python add (create) / drop (delete) | `nox -s unit-<other>` |
| [`.readthedocs.yml`](../../.readthedocs.yml) | `build.tools.python` *(watch `sphinx==4.5.0` compatibility on `3.13+`)* | Python drop when RTD floor hits EOL | `nox -s docs` (`sphinx-build -W`) |
| [`docs/source/changelog.rst`](../source/changelog.rst) | User-visible release notes | Every user-visible change / release | `nox -s docs` |
| [`docs/source/install.rst`](../source/install.rst) | `Supported Python Versions` note and direct dependencies list | Policy or direct-dep change | `nox -s docs` |
| [`CONTRIBUTING.md`](../../CONTRIBUTING.md) & [`docs/source/contributing.rst`](../source/contributing.rst) | Links to maintainer docs (`release-procedure.md`, this file) | New maintainer doc added | `nox -s docs` (for `.rst`) |
| [`release-procedure.md`](../../release-procedure.md) | Release steps, `pip-audit` pointer, `conda-forge` mirroring reminder | Release workflow change | Manual link check |
| [`.circleci/config.yml`](../../.circleci/config.yml) *(legacy, non-blocking)* | Legacy `unit-<ver>` + `lint` jobs on multi-Python `thekevjames/nox` | Removed/replaced during CI migration (`NG1`) | Deferred |
| [`conda-forge/pydata-google-auth-feedstock`](https://github.com/conda-forge/pydata-google-auth-feedstock/) *(external)* | Recipe `python` bounds, direct deps (`requests`, `oauthlib` explicit), and active transitive CVE overrides | Every release with version or dependency changes | Feedstock CI (`pip check`) |

#### Cross-Check Checklist (Living Runbook Summary)

**Adding `<new>`:**
1.  Verify CPython `<new>.0` GA and upstream wheels on PyPI.
2.  Add the Python classifier in `setup.py` and `<new>` to `UNIT_TEST_PYTHON_VERSIONS` in `noxfile.py`.
3.  Create empty placeholder `testing/constraints-<new>.txt`.
4.  Run `uv pip compile --resolution=lowest --no-build --python-version <new> setup.py`, run `uvx pip-audit --strict --aliases`, and run unit tests against `<temp-dir>/lowest-<new>.txt` (see [§4](#4-periodic-minimum-dependency-cve-audit-uv--pip-audit)).
5.  Run `nox -s unit-<new>`, `nox -s lint`, and `nox -s docs`.
6.  Add a `feat:` entry to `docs/source/changelog.rst`.

**Dropping `<old>` → `<new-min>`:**
1.  Confirm `<old>` exited active/maintenance support on Google Cloud policy / `devguide.python.org`.
2.  Update `python_requires` and classifiers in `setup.py`, and remove `<old>` from `UNIT_TEST_PYTHON_VERSIONS` in `noxfile.py`.
3.  Update `build.tools.python` in `.readthedocs.yml` if it pointed to `<old>`.
4.  Delete `testing/constraints-<old>.txt` and populate `testing/constraints-<new-min>.txt`.
5.  Run the [§4](#4-periodic-minimum-dependency-cve-audit-uv--pip-audit) `uv` + `pip-audit` check on `<new-min>` and `<max>`; prune obsolete transitive overrides from both `setup.py` and `testing/constraints-<new-min>.txt`.
6.  Remove version-guard code for `<old>`.
7.  Run `nox -s lint`, `nox -s unit-<new-min>`, `nox -s docs`, and a clean-venv wheel import check without `setuptools`.
8.  Update `docs/source/changelog.rst` *(never yank the last release supporting `<old>`)*.

**Standalone minimum-dependency CVE audit:**
1.  Follow [§4](#4-periodic-minimum-dependency-cve-audit-uv--pip-audit) for `<min>` and `<max>`, update `setup.py` + `testing/constraints-<min>.txt`, verify with `nox -s lint` and `nox -s unit-<min>`, and document changes in `docs/source/changelog.rst`.

**Post-release:**
1.  Follow [`release-procedure.md`](../../release-procedure.md) to publish to PyPI, then mirror Python bounds, direct dependencies (`requests` and `oauthlib` explicit), and active transitive CVE overrides to `conda-forge/pydata-google-auth-feedstock`.

## Alternatives Considered

### Alternative 1: Scientific Python SPEC 0 (36-Month Python Window)
*   **Pros:** Aligns drop dates with `numpy`, `scipy`, and `pandas` (~2 years before CPython EOL).
*   **Cons:** Drops Python versions still supported by Google Cloud client libraries.
*   **Reason for Rejection:** Breaks downstream Google Cloud consumers such as `bigframes`, which require compatibility across CPython's full five-year security-support window.

### Alternative 2: Cutting a Pre-Drop `1.9.2` Patch Release for EOL Python `3.9`/`3.10`
*   **Pros:** Delivers commit `d74cb65` (`0600` credential-file permissions) to Python `3.9` and `3.10`.
*   **Cons:** Requires testing and cutting a release against unsupported runtimes that no longer receive upstream security patches.
*   **Reason for Rejection:** Python `3.9` (EOL `2025-10-31`) and `3.10` (EOL `2026-10-01`) fall outside the support policy; verification effort for EOL interpreters is excluded.

### Alternative 3: Direct-Only CVE Floors — No Transitive Overrides
*   **Pros:** Minimal `INSTALL_REQUIRES` (3–4 entries), lowest solver-conflict and backtracking risk, minimal `conda-forge` mirroring.
*   **Cons:** Pre-populated environments holding old transitive pins are not forced past known CVEs, and `uv pip compile --resolution=lowest` + `pip-audit` reports unresolved advisories in `requests`, `certifi`, `cryptography`, `idna`, `pyasn1`, and `urllib3`.
*   **Reason for Rejection:** Leaves known CVEs reachable in constrained/pre-populated installs; explicit transitive overrides are used instead to clear all reported advisories (`0` findings under `pip-audit`).

### Alternative 4: Severity/Reachability Triage Threshold (Pin Critical/Reachable CVEs Only)
*   **Pros:** Avoids frequent floor churn from routine CA-bundle bumps (`certifi`) or low-severity/unreachable advisories, reducing downstream backtracking onto `1.9.1`.
*   **Cons:** Requires ongoing manual reachability triage and waiver maintenance on every advisory, and leaves lower-severity advisories allowed in minimum graphs.
*   **Reason for Rejection:** Prioritizing zero known CVEs across the lowest resolvable graph avoids per-advisory reachability errors and waiver upkeep; trade-off is higher backtracking risk on pinned older environments (tracked in [Risks & Mitigations](#risks--mitigations)).

### Alternative 5: Two-Step Release (`1.10.0` Wide Floors + `1.11.0` Tight CVE Floors)
*   **Pros:** Delivers `d74cb65` (`0600` credential-file permissions) in `1.10.0` without September–October 2026 dependency floors, so locked Python `3.11+` environments backtrack to `1.10.0` instead of `1.9.1`.
*   **Cons:** Doubles release, tagging, changelog, and `conda-forge` feedstock churn during bootstrap and leaves a release with known vulnerable lower bounds permanently published on PyPI.
*   **Reason for Rejection:** Avoids publishing an intermediate release with vulnerable lower bounds and extra release overhead; ships `d74cb65` and the zero-CVE floors together in a single release (`1.10.0`).

### Alternative 6: Lower `google-auth[requests] >= 2.16.0` with `rsa >= 4.7`
*   **Pros:** Supports older `google-auth` (`2.16.0`–`2.48.x`) without imposing `cryptography >= 50.0.0`, while still passing `pip-audit`.
*   **Cons:** Forces pure-Python `rsa` as a permanent orphan dependency for every user on `google-auth >= 2.49.1` (which removed `rsa`), retains `six` and `cachetools` at the floor, and leaves `cryptography` unbounded for users on newer `google-auth`.
*   **Reason for Rejection:** `google-auth >= 2.49.1` with `cryptography >= 50.0.0` avoids installing orphan `rsa`, removes `six`/`cachetools`, and bounds `cryptography` against reported CVEs.

### Alternative 7: Keeping `google-auth-oauthlib >= 0.4.6` (`2021-09-01`)
*   **Pros:** Minimizes version jump (first `0.4.x` release dropping `six`; passes `pip-audit`).
*   **Cons:** Pairs a 5-year-old `0.x` release (`2021`) with `2026` `google-auth` / `oauthlib 4.x`, and retains dead OOB code paths (`_OOB_REDIRECT_URI`).
*   **Reason for Rejection:** `google-auth-oauthlib >= 1.0.0` (`2023-02-07`, ~3.8 years old) eliminates `0.x` lag and deprecated OOB flow with zero CVEs and low backtracking risk (note: both `0.4.6` and `1.0.0`–`1.5.0` declare `requests-oauthlib >= 0.7.0`).

### Alternative 8: Keeping Speculative Upper Bounds (`<3.0dev` on `google-auth`)
*   **Pros:** Shields released wheels if a future `google-auth 3.0` introduces breaking API changes.
*   **Cons:** Blocks downstream upgrades even when `pydata-google-auth`'s small API surface remains compatible, causing resolver deadlocks until a new release ships.
*   **Reason for Rejection:** Upper bounds are restricted to verified incompatibilities; monitor `google-auth 3.0` releases via periodic test runs instead.

### Alternative 9: Repo-Local `packaging` Checker or Ephemeral `uv pip compile --resolution=lowest-direct`
*   **Pros:** A custom `packaging` helper supports PEP 508 markers, `!=`, inline `#` comments, and exact-set stale-pin checks (avoiding `google-cloud-testutils`). Ephemeral `uv pip compile --resolution=lowest-direct` eliminates checked-in constraint files altogether.
*   **Cons:** Writing a custom checker now adds unnecessary repo-owned code when zero markers or `!=` clauses exist; ephemeral `uv` constraints require `uv` for standard `nox -s unit-<min>` runs and hide pinned versions from git diffs.
*   **Reason for Rejection:** Reusing `google-cloud-testutils` `lower-bound-checker` against checked-in `testing/constraints-<min>.txt` matches Google Cloud Python repo conventions with zero bespoke parser code.

### Alternative 10: Blocking Every PR on `pip-audit`
*   **Pros:** Flags newly disclosed advisories on the next PR.
*   **Cons:** Breaks unrelated bugfix or doc PRs whenever a new advisory is published or PyPI/OSV has a network outage.
*   **Reason for Rejection:** Periodic, out-of-band execution decouples unrelated PR velocity from external vulnerability feeds and network availability.

## Risks & Mitigations

| Risk / Limit | Failure Mode / Impact | Trigger | Mitigation |
| :--- | :--- | :--- | :--- |
| **Backtracking onto `1.9.1`** | Locked Python `3.11+` environments holding pre-September/October 2026 transitive pins (`oauthlib<4`, `cryptography<50`, `urllib3<2.8`, `pyasn1<0.6.5`, `certifi<2026.10.18`) backtrack to `1.9.1`, **missing commit `d74cb65`'s `0600` credential-file fix** (`#93`). | Single release bundling `d74cb65` with 32–78-day-old CVE floors (`NG4`). | Never yank `1.9.1`. If a critical consumer (e.g., `bigframes`) hits a solver conflict, publish a follow-up release adjusting the conflicting bound; yank only if uninstallable/broken. |
| **Long-lived transitive CVE overrides** | `requests` and `google-auth` rarely raise minimum floors for routine advisories, so the 6 overrides act as long-lived pins (requiring updates on new CVEs and orphan risk if upstream drops a package). | New transitive advisory or upstream refactor. | Re-check parent `Requires-Dist` manually during periodic [§4](#4-periodic-minimum-dependency-cve-audit-uv--pip-audit) audits and prune obsolete entries from both `setup.py` and `testing/constraints-<min>.txt`. |
| **Silent stale constraint pins** | `lower-bound-checker` uses `.issuperset()`, so forgetting to delete a pruned override pin in `testing/constraints-<min>.txt` still passes `nox -s lint`. | Removing an entry from `setup.py` `INSTALL_REQUIRES`. | Manually delete matching `==` lines whenever removing overrides; re-evaluate an exact-set check if overrides churn frequently. |
| **`conda-forge` post-release lag** | `conda-forge` runs `pip check` against wheel `METADATA`; if a 32–45-day-old floor is not yet packaged on `conda-forge`, conda users wait on `1.9.1`. | Asynchronous post-release feedstock update. | Mirror Python bounds, explicit `requests` & `oauthlib`, and all active transitive overrides in `conda-forge/pydata-google-auth-feedstock` right after PyPI upload. |
| **Uncapped `google-auth` (`<3.0dev` dropped)** | A breaking `google-auth 3.0` could break installed wheels once `google-auth-oauthlib` also lifts its `<3.0.0` cap. | `google-auth 3.0` release. | Run `nox -s unit-<other>` against latest PyPI releases during maintenance; add a verified upper bound in a patch release if an actual break occurs. |
| **Unpinned transitives & mocked unit tests** | `unit-<min>` floats 5 unpinned transitives (`requests-oauthlib==0.7.0`, etc.); mocked unit tests skip live HTTP/OAuth flows. | Incompatibility in `requests-oauthlib==0.7.0` or `oauthlib 4.x`. | Add an offline `InstalledAppFlow.authorization_url()` + `Request()` unit test in `test_auth.py`; run Stage 3 in [§4](#4-periodic-minimum-dependency-cve-audit-uv--pip-audit) against `<temp-dir>/lowest-<ver>.txt` on `<min>` and `<max>`. |
| **Test-tool vs. runtime `-c` conflict** | `default(session)` applies `-c testing/constraints-<min>.txt` to both test tools (`pytest`, `pyfakefs`, `pytest-cov`) and `-e .`. | Runtime override incompatible with a test tool. | Decouple test-tool `session.install(...)` from `-c` if a solver conflict arises. |
| **Beta linter dep & RTD Sphinx limit** | `google-cloud-testutils` is `Development Status :: 4 - Beta` (classifiers through `3.14`), pulls `google-auth` + compiled `cryptography`/`cffi`, and shares `lint` with `black==22.12.0`. RTD `sphinx==4.5.0` breaks on Python `3.13+` (`imghdr` removed). | Python `3.13+` RTD bump or `click`/`packaging` conflict in `lint`. | Pin `google-cloud-testutils>=1.7.1`; verify `nox -s lint` locally; upgrade Sphinx before moving `.readthedocs.yml` past Python `3.12` (`NG11`). |
| **Legacy CircleCI failures (`NG1`)** | `c0ec8aa` swapped `.circleci/config.yml` to `unit-3-14`/`unit-3-15` on deprecated `thekevjames/nox` (`error_on_missing_interpreters = True`). | Running legacy CircleCI workflow. | CircleCI is legacy/non-blocking and slated for migration (`NG1`); run all `nox` checks locally before merging. |

## Non-Functional Requirements

*   **Security:** Adopted `2026-12-02` lower bounds clear all 64 baseline advisories (`0` findings under `uvx pip-audit --no-deps --disable-pip --strict --aliases` on Python `3.11` and `3.15`).
*   **Tooling overhead:** Cold `nox -s lint` requires network access to install `google-cloud-testutils` (and its transitives including `google-auth`/`cryptography`/`cffi`) plus PEP 517 build isolation for `pip install --no-deps -e .` (until `pyproject.toml` migration). Local `uv pip compile --resolution=lowest --no-build` measured `346 ms` (Python `3.11`) and `4 ms` warm-cache (`3.15`).
*   **Rollout & rollback:** Publish a single feature release (`1.10.0`) with `Requires-Python: >=3.11`. Never yank `1.9.1`. Because PyPI forbids overwriting releases, handle downstream regressions via a follow-up release and mirrored `conda-forge` update.

## Additional Resources

*   [Google Cloud Supported Python Versions](https://docs.cloud.google.com/python/docs/supported-python-versions) *(authoritative policy)*
*   [CPython Release Schedule (`devguide.python.org`)](https://devguide.python.org/versions/) *(upstream EOL table)*
*   [Scientific Python SPEC 0](https://scientific-python.org/specs/spec-0000/) *(contrasted policy, not followed)*
*   [`google-cloud-testutils` (`lower-bound-checker`)](https://github.com/googleapis/google-cloud-python/tree/main/packages/google-cloud-testutils)
*   [`pip-audit` (PyPA)](https://pypi.org/project/pip-audit/)
*   [Open Source Vulnerabilities (OSV)](https://osv.dev/)
*   [`uv` documentation (Astral)](https://docs.astral.sh/uv/)
*   [`conda-forge/pydata-google-auth-feedstock`](https://github.com/conda-forge/pydata-google-auth-feedstock/)
*   Repository files: see [Canonical File Inventory](#5-canonical-file-inventory-and-living-runbook).

## Future Improvements

*   **CI/CD migration (`NG1`):** Migrate off CircleCI / `thekevjames/nox` to pinned per-version Python images, decouple `cover` from `DEFAULT_PYTHON_VERSION` (single-Python images cannot run `unit-3.XX cover` when `cover` pins `3.11`), wire `nox -s docs` and wheel checks, and add an optional scheduled `uv` + `pip-audit` job.
*   **`release-please` automation (`NG2`):** Automate version bumps and changelog entries.
*   **Packaging and dev-tool modernization (`NG11`):** Migrate static metadata to PEP 621 `pyproject.toml`, replace `python setup.py check` / `python setup.py sdist bdist_wheel` with `pyproject-build` and `twine check`, and upgrade `black==22.12.0` and `sphinx==4.5.0` (before `.readthedocs.yml` reaches Python `3.13+`).
*   **Standalone `chore:` cleanup & contributing guide refresh (`NG11`):** Remove unrelated dead files/config, `synthtool` leftovers, Python 2 idioms, stale URLs, and backfill the `1.9.1` changelog heading in a separate `chore:` PR; fix legacy `master` links, `ENH:`/`BUG:` prefixes, `tests/system.py`, `doc/source/changelog.rst` typo in `docs/source/contributing.rst`, and `pypdata-google-auth` typo in [`docs/source/index.rst`](../source/index.rst).
*   **Orthogonal test matrix corners:** Automate `(min Python, latest deps)` and `(max Python, min deps)` runs once new CI lands.
*   **Marker-aware parity checker:** Required when a future bump adds a `python_version` marker or any specifier unsupported by `lower-bound-checker` (`!=`, `<=`, `~=`, `>`, or 3+ clauses); `nox -s lint` fails until migrated.

--------------------------------------------------------------------------------

## Detailed Implementation Plan

*(Ephemeral rollout plan for branch `py-3.11` on top of `HEAD` `8db3f4c` — remove this section and leave a one-line link to the bootstrap PR once merged.)*

**Already completed in `origin/main..8db3f4c` (no further edits planned here):**
*   `.circleci/config.yml` (`unit-3-9`/`3-10` swapped to `unit-3-14`/`3-15` in `c0ec8aa`; legacy/non-blocking per `NG1`, no further edits).
*   `.readthedocs.yml` (`build.tools.python` set to `"3.11"`).
*   `testing/constraints-3.9.txt` and `testing/constraints-3.10.txt` (deleted).
*   `tests/system/test_auth.py` (`mock` fallback removed).
*   `setup.py` `python_requires=">=3.11"` and classifiers `3.11`–`3.15`; `noxfile.py` version lists, `docs` session `-r docs/requirements-docs.txt`, removed `synthtool` header / `from __future__ import absolute_import` / `SPHINX_VERSION` / `mock`; Python 2 `object`/`super`/`mock`/`six.moves` shims in `cache.py` and unit tests; `release-procedure.md` `--universal` removal and line 34; `setuptools` removal from `ci/requirements-conda.txt` and `requirements-dev.txt` *(both files slated for deletion in the separate `chore:` PR)*.
*   `docs/designs/python_version_policy.md` (committed at `8db3f4c`; revised here).

**Explicitly untouched (excluded from write allowlist):** `testing/constraints-3.12.txt`, `testing/constraints-3.13.txt`, `testing/constraints-3.14.txt`, `testing/constraints-3.15.txt` (remain 0-byte empty placeholders).

**Write Allowlist (12 repository-relative files — unrelated cleanups split into a separate `chore:` PR per `NG11`):**

| Action | Repository-Relative Path | Phase |
| :--- | :--- | :---: |
| Modify | [`setup.py`](../../setup.py) | 1 |
| Modify | [`testing/constraints-3.11.txt`](../../testing/constraints-3.11.txt) | 1 |
| Modify | [`noxfile.py`](../../noxfile.py) | 1 |
| Modify | [`pydata_google_auth/cache.py`](../../pydata_google_auth/cache.py) | 2 |
| Modify | [`pydata_google_auth/auth.py`](../../pydata_google_auth/auth.py) | 2 |
| Modify | [`tests/unit/test_auth.py`](../../tests/unit/test_auth.py) | 2 |
| Modify | [`docs/designs/python_version_policy.md`](./python_version_policy.md) | 3 |
| Modify | [`CONTRIBUTING.md`](../../CONTRIBUTING.md) | 3 |
| Modify | [`release-procedure.md`](../../release-procedure.md) | 3 |
| Modify | [`docs/source/install.rst`](../source/install.rst) | 3 |
| Modify | [`docs/source/contributing.rst`](../source/contributing.rst) | 3 |
| Modify | [`docs/source/changelog.rst`](../source/changelog.rst) | 3 |

*(12 modified paths total; 0 created, 0 deleted in this PR.)*

### Phase 1: Packaging Floors, Constraints, and `nox` Parity Enforcement

*(Apply all three files together so `nox -s lint` and `nox -s unit-3.11` stay green at the Phase 1 checkpoint.)*

#### 1. [`setup.py`](../../setup.py) (Modify)
*   Add a 2-line comment above `INSTALL_REQUIRES` pointing to `docs/designs/python_version_policy.md` (no upper bounds except verified incompatibilities; mirror lower bounds in `testing/constraints-<min>.txt`).
*   Replace `INSTALL_REQUIRES` (lines 22–25) with canonical lowercase hyphenated names in two commented groups:
    ```python
    INSTALL_REQUIRES = [
        # Direct dependencies
        "google-auth[requests] >= 2.49.1",
        "google-auth-oauthlib >= 1.0.0",
        "oauthlib >= 4.0.1",
        # Transitive CVE overrides (long-lived; re-check during periodic pip-audit runs)
        # Parent: google-auth[requests] (PYSEC-2023-74, PYSEC-2026-1872, PYSEC-2026-1873, PYSEC-2026-2275)
        "requests >= 2.33.0",
        # Parent: requests (PYSEC-2023-135, PYSEC-2024-230, PYSEC-2026-4320)
        "certifi >= 2026.10.18",
        # Parent: google-auth (PYSEC-2026-3552 and 16 earlier advisories on 38.0.3-49.0.0)
        "cryptography >= 50.0.0",
        # Parent: requests (PYSEC-2024-60, PYSEC-2026-215)
        "idna >= 3.15",
        # Parent: google-auth via pyasn1-modules (PYSEC-2026-2263, PYSEC-2026-3455..3457, CVE-2026-119194..119197)
        "pyasn1 >= 0.6.5",
        # Parent: requests (PYSEC-2026-4177 and 10 earlier advisories)
        "urllib3 >= 2.8.0",
    ]
    ```
    *(Leave `# -*- coding: utf-8 -*-`, `test_suite="tests"` at line 53, and `encoding="utf-8"` on `open()` at lines 12 and 18 for the separate `chore:` PR.)*

#### 2. [`testing/constraints-3.11.txt`](../../testing/constraints-3.11.txt) (Modify)
*   Rewrite header with standalone `#` lines only: link to `docs/designs/python_version_policy.md`, note `google-cloud-testutils 1.7.1` (`lower-bound-checker`) formatting rules (standalone `#` comments above pins only, omit extras, never run `lower-bound-checker update`, manually remove stale pins), and add a note reminding maintainers to mirror active overrides and explicit `requests`/`oauthlib` in `conda-forge/pydata-google-auth-feedstock`.
*   Pin exact `==` lower bounds matching `setup.py`:
    ```text
    # Direct dependencies
    google-auth==2.49.1
    google-auth-oauthlib==1.0.0
    oauthlib==4.0.1
    # Transitive CVE overrides
    requests==2.33.0
    certifi==2026.10.18
    cryptography==50.0.0
    idna==3.15
    pyasn1==0.6.5
    urllib3==2.8.0
    ```

#### 3. [`noxfile.py`](../../noxfile.py) (Modify)
*   Derive `DEFAULT_PYTHON_VERSION` and `SYSTEM_TEST_PYTHON_VERSIONS` from `UNIT_TEST_PYTHON_VERSIONS` (lines 27–29):
    ```python
    UNIT_TEST_PYTHON_VERSIONS = ["3.11", "3.12", "3.13", "3.14", "3.15"]
    _SORTED_PYTHON_VERSIONS = sorted(
        UNIT_TEST_PYTHON_VERSIONS,
        key=lambda v: tuple(int(p) for p in v.split(".")),
    )
    DEFAULT_PYTHON_VERSION = _SORTED_PYTHON_VERSIONS[0]
    SYSTEM_TEST_PYTHON_VERSIONS = [
        _SORTED_PYTHON_VERSIONS[0],
        _SORTED_PYTHON_VERSIONS[-1],
    ]
    ```
*   Remove `"system"` and `"blacken"` from default `nox.options.sessions` (lines 34–42); both remain callable via `nox -s blacken` / `nox -s system`.
*   In `lint(session)` (lines 48–61), keep `--append-config .flake8` until the separate `chore:` PR deletes `setup.cfg`, add `"google-cloud-testutils>=1.7.1"`, install metadata without deps, and run `lower-bound-checker`:
    ```python
    session.install("flake8", BLACK_VERSION, "google-cloud-testutils>=1.7.1")
    session.install("--no-deps", "-e", ".")
    session.run("black", "--check", *BLACK_PATHS)
    session.run("flake8", "--append-config", ".flake8", "pydata_google_auth", "tests")
    constraints_path = str(
        CURRENT_DIRECTORY / "testing" / f"constraints-{session.python}.txt"
    )
    session.run(
        "lower-bound-checker",
        "check",
        "--package-name",
        "pydata-google-auth",
        "--constraints-file",
        constraints_path,
    )
    ```
*   In `default(session)` (immediately after `session.install("-e", ".", "-c", constraints_path)` at line 95), add:
    ```python
    session.run("python", "-m", "pip", "list")
    session.run("python", "-m", "pip", "check")
    ```

*   **Phase 1 Checkpoint:** Run `nox -s lint` (confirm `black --check`, `flake8`, and `lower-bound-checker check` exit `0`), then run one negative spot-check (temporarily alter one floor in `setup.py`, confirm `nox -s lint` exits non-zero, revert, and re-run `nox -s lint` to confirm exit `0`). Run `nox -s unit-3.11 cover` (confirm `pip list` shows all 9 exact pins, `pip check` exits `0`, tests pass, and `coverage report --fail-under=60` exits `0`).

### Phase 2: Package Import Fix, Dead OOB Fallback Removal, and Offline Contract Test

#### 4. [`pydata_google_auth/cache.py`](../../pydata_google_auth/cache.py) (Modify)
*   Add explicit top-level imports alongside line 11 (`import google.oauth2.credentials`):
    ```python
    import google.auth.exceptions
    import google.auth.transport.requests
    ```
    *(No custom subprocess/import-loader unit test; `IOError` → `OSError` renames at lines 85, 236, 244 stay in the separate `chore:` PR.)*

#### 5. [`pydata_google_auth/auth.py`](../../pydata_google_auth/auth.py) (Modify)
*   Remove the dead `flow._OOB_REDIRECT_URI` fallback in `_run_webapp()` (lines 42–46), removed in `google-auth-oauthlib >= 1.0.0` (`get_user_credentials()` always assigns `redirect_uri = WEBAPP_REDIRECT_URI` or the caller's custom `redirect_uri` when `not use_local_webserver`):
    ```python
    def _run_webapp(flow, redirect_uri, **kwargs):
        flow.redirect_uri = redirect_uri
    ```
    *(Keep `auth.py:385` `redirect_uris` unchanged because `redirect_uri` is `None` when `use_local_webserver=True`; keep `IOError` → `OSError` at line 232 for the separate `chore:` PR.)*

#### 6. [`tests/unit/test_auth.py`](../../tests/unit/test_auth.py) (Modify)
*   Add a deterministic offline contract test exercising `google_auth_oauthlib.flow.InstalledAppFlow.from_client_config(...).authorization_url()` (with a dummy `"installed"` client config dict and `TEST_SCOPES`) and `google.auth.transport.requests.Request()` so the `google-auth-oauthlib` → `requests-oauthlib` → `oauthlib` → `requests` glue layer runs automatically on every `unit-<ver>` pass. *(Leave `# -*- coding: utf-8 -*-` header removal for the separate `chore:` PR.)*

*   **Phase 2 Checkpoint:** Run `nox -s lint`, `nox -s unit-3.11 cover`, and `nox -s unit-3.12`, `unit-3.13`, `unit-3.14`, `unit-3.15` (all five unit sessions exit `0`).

### Phase 3: Policy and User-Facing Documentation

#### 7. [`docs/designs/python_version_policy.md`](./python_version_policy.md) (Modify)
*   Update and commit this living design document.

#### 8. [`CONTRIBUTING.md`](../../CONTRIBUTING.md) (Modify)
*   Append a `## Maintainer Documentation` section with relative Markdown links to `./release-procedure.md` and `./docs/designs/python_version_policy.md`. *(Leave line 4 `http://` → `https://` for the separate `chore:` PR.)*

#### 9. [`release-procedure.md`](../../release-procedure.md) (Modify)
*   Insert a first bullet before line 3 linking to `./docs/designs/python_version_policy.md` for running the periodic `uv` + `pip-audit` check before releasing.
*   Extend the indented `conda-forge` block (after line 34) to note mirroring explicit `requests`, `oauthlib`, and all active `# Transitive CVE overrides` from `setup.py` (plus noting `python_version` markers affect `noarch: python` recipes if ever added). *(Leave line 16 `python setup.py sdist bdist_wheel` deferred per `NG11` and line 30 rST-to-Markdown link fix for the separate `chore:` PR.)*

#### 10. [`docs/source/install.rst`](../source/install.rst) (Modify)
*   Insert a `Supported Python Versions` section (`-` underline) immediately after `Install from Source` (before `Dependencies` at line 35) stating `pydata-google-auth` follows the [Google Cloud Supported Python Versions policy](https://docs.cloud.google.com/python/docs/supported-python-versions) and directing users to PyPI metadata (`https://pypi.org/project/pydata-google-auth/`) for currently supported versions (no hardcoded table).
*   Under `Dependencies` (after line 41), append `oauthlib` using an **anonymous `__` rST hyperlink** (line 41 already contains an anonymous `oauthlib` link; using `_` triggers a `sphinx-build -W` duplicate-target error):
    ```rst
    - `oauthlib <https://github.com/oauthlib/oauthlib>`__: OAuth 2.0 protocol support and error types
    ```

#### 11. [`docs/source/contributing.rst`](../source/contributing.rst) (Modify)
*   Append a `Maintainer documentation` section (`=` underline matching existing H2s) after line 464 linking via full HTTPS GitHub `main` URLs (`https://github.com/pydata/pydata-google-auth/blob/main/release-procedure.md` and `https://github.com/pydata/pydata-google-auth/blob/main/docs/designs/python_version_policy.md`).

#### 12. [`docs/source/changelog.rst`](../source/changelog.rst) (Modify)
*   Insert an unreleased entry at the top (above `.. _changelog-1.9.0:`, or above `.. _changelog-1.9.1:` if the separate `chore:` PR backfilling `1.9.1` merges first), labeled as feature updates (not `**Breaking Change:**`) using rST double backticks:
    ```rst
    .. _changelog-unreleased:

    Unreleased
    ----------

    - Drop support for Python 3.9 and 3.10; add support for Python 3.14 and 3.15
    - Declare ``google-auth[requests]`` and ``oauthlib`` explicitly and drop ``<3.0dev`` upper bound on ``google-auth``
    - Raise minimum dependency bounds (``google-auth >= 2.49.1``, ``google-auth-oauthlib >= 1.0.0``, ``oauthlib >= 4.0.1``) and add CVE-motivated transitive floors (``requests >= 2.33.0``, ``certifi >= 2026.10.18``, ``cryptography >= 50.0.0``, ``idna >= 3.15``, ``pyasn1 >= 0.6.5``, ``urllib3 >= 2.8.0``)
    ```
    *(Note: when cutting `1.10.0`, also ensure commit `d74cb65` — save credentials file with mode `0600`, `` :issue:`93` `` — is listed under the release heading.)*

*   **Phase 3 Checkpoint:** Run `nox -s docs` (`sphinx-build -W`; confirm exit `0`). Verify relative Markdown links resolve locally; check `blob/main/docs/designs/python_version_policy.md` path spelling pre-merge (returns HTTP 404 until merged to `main`).

### Verification Plan (Final Pre-Merge Gate)

Because legacy CircleCI is non-blocking (`NG1`), run all commands locally before merging:

1.  **Lint & unit suites:** Run `nox -s lint`, `nox -s unit-3.11 cover`, and all four remaining unit sessions (`unit-3.12` through `unit-3.15`).
2.  **Build artifacts, wheel metadata, and sdist exclusion:**
    ```bash
    rm -rf dist/
    uvx --from build pyproject-build
    uvx twine check dist/*
    tar -tzf dist/*.tar.gz | grep -q 'docs/designs' && exit 1 || echo "docs/designs excluded from sdist"
    ```
    Inspect wheel `METADATA` to confirm `Requires-Python: >=3.11`, classifiers `3.11`–`3.15`, all 9 `Requires-Dist` entries (no `<3.0dev`), and no `setuptools`.
3.  **`setuptools`-free / `six`-free clean-venv wheel check:**
    ```bash
    uv venv --python 3.11 --no-seed <temp-dir>/clean-3.11
    uv pip install --python <temp-dir>/clean-3.11/bin/python -c testing/constraints-3.11.txt dist/*.whl
    <temp-dir>/clean-3.11/bin/python -c "import importlib.util, pydata_google_auth; assert importlib.util.find_spec('setuptools') is None; assert importlib.util.find_spec('six') is None"
    ```
4.  **Periodic CVE audit & lowest-graph unit test (`3.11` and `3.15`):** Run Stages 1–3 from [§4](#4-periodic-minimum-dependency-cve-audit-uv--pip-audit) for `<ver>` = `3.11` and `3.15`, confirming `No known vulnerabilities found` and passing unit tests against both compiled lowest graphs.
5.  **Docs build:** Run `nox -s docs` and confirm exit `0` (`-W` fails on warnings).
6.  **System tests (scope caveat):** `tests/system/test_auth.py` requires interactive browser OAuth credentials. Running `RUN_SYSTEM_TESTS=false nox -s system-3.11` exits via `session.skip` before executing `system()` install steps or importing `tests/system/test_auth.py`; use `nox -s system-3.11 -- --collect-only` if verifying non-interactive session setup.
7.  **Workspace artifact cleanup:** Remove generated `.coverage`, `unit_*_sponge_log.xml`, `dist/`, `*.egg-info`, and `<temp-dir>`, and confirm `git status` shows only allowlisted files before committing.

### Post-Release Follow-Up

When cutting `1.10.0`, follow [`release-procedure.md`](../../release-procedure.md), keep `1.9.1` un-yanked on PyPI, verify live HTTP 200 on the new `blob/main/docs/designs/python_version_policy.md` links in `contributing.rst`, and update `conda-forge/pydata-google-auth-feedstock` asynchronously with the new Python bounds, explicit `requests` and `oauthlib`, and all active transitive CVE overrides.
