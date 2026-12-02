# Python Version Support Policy and Minimum Dependency Testing

*   **Author:** Tim Swena
*   **Status:** Draft
*   **Date:** 2026-12-02
*   **Document Type:** Living policy, design, and maintainer runbook (synchronized periodically via `/egm-drift`)
*   **Baseline Commit:** `c0ec8aa` on branch `py-3.11` (`feat: drop Python 3.9 & 3.10 and add support for 3.14 & 3.15`)

--------------------------------------------------------------------------------

## Overview

`pydata-google-auth` is a small authentication helper library (six hand-written modules under `pydata_google_auth/`) published on PyPI and `conda-forge` (`pydata-google-auth-feedstock`). This single living document serves `pydata-google-auth` maintainers as both the design record and the standing procedure for:

1.  **Supported Python versions:** Following the [Google Cloud Supported Python Versions policy](https://docs.cloud.google.com/python/docs/supported-python-versions), which takes precedence over the [CPython Release Schedule](https://devguide.python.org/versions/) (referenced as upstream lifecycle context) whenever the two diverge. By contrast, Scientific Python [SPEC 0](https://scientific-python.org/specs/spec-0000/) drops Python versions 36 months after initial release (roughly two years before CPython end-of-life); `pydata-google-auth` does **not** follow SPEC 0 because downstream consumers such as `bigframes` (BigQuery DataFrames) rely on the full five-year Google Cloud active and security-support window.
2.  **Minimum dependency floors and periodic CVE audits:** Declaring every explicitly used runtime dependency in [`setup.py`](../../setup.py) without speculative upper bounds, adding transitive dependency floors only when needed to avoid a known vulnerability (CVE), using PEP 508 `python_version` markers when lower bounds conflict across supported Python versions, and checking the lowest resolvable runtime graph periodically with `pip-audit` via `uv`.
3.  **Automated lower-bound enforcement and dead-code cleanup:** Using `google-cloud-testutils` (`lower-bound-checker`) inside `nox` to verify that [`setup.py`](../../setup.py) lower bounds match `testing/constraints-<ver>.txt` (retaining per-version placeholder files), applying an initial vulnerability audit to update the `py-3.11` baseline minimums, and removing dead code, dead dependencies, and obsolete config files.

External policy tables and live version matrices are not copied into this document; [`setup.py`](../../setup.py) is the authoritative record of currently supported Python versions and dependency bounds.

## The Problem

Until commit `c0ec8aa`, `pydata-google-auth` had no written policy or repeatable checklist explaining which Python versions it supports, when to drop end-of-life (EOL) runtimes, how to choose minimum dependency versions, or how to verify those minimums stay valid. Bootstrapping Python `3.11+` exposed five concrete risks:

1.  **No documented rationale for support windows:** Contributors coming from the PyData ecosystem commonly expect SPEC 0 drop dates, while Google Cloud downstream libraries such as `bigframes` require support through CPython's five-year security window. Without a written policy and a tie-breaker between Google Cloud documentation and `devguide.python.org`, maintainers face recurring ambiguity over when to drop an old Python version or add a new one.
2.  **Silent drift between declared minimums and tested constraints:** `nox` passes `-c testing/constraints-{session.python}.txt` unconditionally ([`noxfile.py`](../../noxfile.py)), yet nothing checks that the pinned file matches `INSTALL_REQUIRES` in [`setup.py`](../../setup.py). If a maintainer raises a floor in [`setup.py`](../../setup.py) or drops `<min>` without copying pins into the next version's constraints file, `nox` passes while testing the latest releases instead of the declared minimums.
3.  **Outdated lower bounds on modern Python:** Commit `c0ec8aa` removed `setuptools` from `INSTALL_REQUIRES`, leaving `google-auth >=1.25.0, <3.0dev` (February 2021) and `google-auth-oauthlib >=0.4.0` (June 2019) pinned in [`testing/constraints-3.11.txt`](../../testing/constraints-3.11.txt). Empirical checks in `.nox/unit-3-11` show `google-auth==1.25.0` still imports under `setuptools 84.2.1` (PEP 420 namespace layout, without `pkg_resources`), **but** it lacks the `[requests]` extra (only `aiohttp` exists in `1.25.0`, first added in `2.16.0`), declares `setuptools>=40.3.0` itself, pulls legacy `six` and pure-Python `rsa`, and caps `cachetools<5.0`. Auditing that lowest resolvable baseline with `uv pip compile --resolution=lowest --no-build` and `pip-audit` on `2026-12-02` reported **64 known vulnerabilities across 8 packages**. Meanwhile, the `<3.0dev` cap on `google-auth` can block compatible downstream upgrades when a new major release ships.
4.  **Undeclared direct dependencies and implicit import order:** [`pydata_google_auth/auth.py`](../../pydata_google_auth/auth.py) directly imports `oauthlib.oauth2.rfc6749.errors` and `google.auth.transport.requests` (which requires `requests`), yet neither `oauthlib` nor `requests` / `google-auth[requests]` is declared in [`setup.py`](../../setup.py). [`pydata_google_auth/cache.py`](../../pydata_google_auth/cache.py) also references `google.auth.transport.requests.Request()` and `google.auth.exceptions.RefreshError` without importing either submodule, relying on import order from `__init__.py`.
5.  **False negatives when checking minimums for CVEs:** Running `pip install -e . -c testing/constraints-<min>.txt` constrains only the packages named in that file and floats every other transitive dependency to its latest PyPI release. Auditing that environment with `pip-audit` hides known vulnerabilities in older transitive versions still permitted by [`setup.py`](../../setup.py). Conversely, adding *all* transitive packages into `INSTALL_REQUIRES` couples `pydata-google-auth` permanently to upstream internals, causes solver conflicts, and risks causing `pip` to backtrack users onto older library versions that lack security fixes (such as commit `d74cb65`'s `0600` credential-file permissions).

The proposed solution replaces ad-hoc manual updates with one living policy and runbook under `docs/designs/`, enforces lower-bound parity automatically in `nox` using `google-cloud-testutils`, documents periodic isolated `pip-audit` checks over lowest-resolved transitive trees, declares all direct dependencies without speculative upper bounds, bumps outdated/vulnerable baseline floors, and removes verified dead code, dead dependencies, and obsolete config files.

## Goals

*   **G1 — Clear, authoritative version policy:** Establish in a single living `docs/designs/` document that `pydata-google-auth` supports non-EOL Python versions per Google Cloud's policy (which wins over `devguide.python.org/versions/` in any discrepancy), explicitly explain why SPEC 0 is not used (`bigframes` and similar downstream users), and define non-binding "as soon as possible" triggers for both dropping and adding Python versions.
*   **G2 — Repeatable maintainer runbook:** Document every file, inline comment convention, prerequisite, and local verification command required to add a Python version, drop an EOL Python version, or audit and raise minimum dependency bounds—including `conda-forge/pydata-google-auth-feedstock` reminders and cross-links from repository entry points.
*   **G3 — Complete, accurate direct dependency metadata:** Declare all explicitly used runtime dependencies in [`setup.py`](../../setup.py) (`google-auth[requests]`, explicit `requests`, `google-auth-oauthlib`, and `oauthlib`, leaving `google.colab` optional), add the missing explicit submodule imports in [`pydata_google_auth/cache.py`](../../pydata_google_auth/cache.py), and drop the `<3.0dev` upper bound on `google-auth`.
*   **G4 — Minimal, CVE-safe dependency floors without permanent transitive bloat:** Run an initial local `pip-audit` over the lowest-resolvable runtime tree (`uv pip compile --resolution=lowest`) and bump minimum floors where needed so Python `3.11+` installs provide `google-auth[requests]`, stop pulling `setuptools` transitively, and avoid known CVEs. Allow true transitive dependency floors in [`setup.py`](../../setup.py) *only* as annotated, temporary overrides when raising a direct dependency does not resolve a CVE, and use PEP 508 `python_version` markers when minimum floors conflict across supported Python versions—with standalone comments in [`setup.py`](../../setup.py) and `testing/constraints-<ver>.txt` explaining marker-branch files, `conda-forge` `noarch: python` impacts, and override removal triggers.
*   **G5 — Automated lower-bound parity in `nox`:** Enforce parity between [`setup.py`](../../setup.py) lower bounds and `testing/constraints-<ver>.txt` in `nox` by reusing `google-cloud-testutils` (`lower-bound-checker`) where supported, while retaining per-version placeholder constraint files (`testing/constraints-3.12.txt`..`3.15.txt`) and logging resolved packages (`pip list` / `pip check`) during unit sessions.
*   **G6 — Removal of dead code, dead dependencies, and obsolete config:** Remove verified dead code, unused dependencies, and obsolete config files across the repository (listed in [Technical Plan §5](#5-dead-code-dead-dependencies-and-dead-config-cleanup)).
*   **G7 — Discoverable living documentation:** Maintain one living design file under `docs/designs/` (indexed by `docs/designs/README.md`, synchronized periodically with `/egm-drift`), cross-linked from [`CONTRIBUTING.md`](../../CONTRIBUTING.md), [`release-procedure.md`](../../release-procedure.md), [`docs/source/contributing.rst`](../source/contributing.rst), and a brief user-facing support note in [`docs/source/install.rst`](../source/install.rst), without breaking Sphinx `-W` builds or bloating source distributions.

## Non-Goals

*   **NG1 — CircleCI and CI/CD redesign:** Replacing the deprecated `thekevjames/nox` Docker image, converting jobs to a CircleCI 2.1 matrix, adding wheel caches, wiring scheduled CI audit workflows, and updating GitHub branch-protection required checks are deferred to a separate CI/CD design. Maintainers test Python `3.14` and `3.15` locally in the interim.
*   **NG2 — Package versioning mechanism and automated release management (`release-please`):** Changing how the package version is stored/generated (handled separately outside this design) and automating release bumps/changelogs with `release-please` are deferred to separate work.
*   **NG3 — Adopting SPEC 0 or binding deprecation SLAs:** No 36-month drop schedule, formal deprecation-warning window, or fixed calendar SLA beyond best-effort "as soon as possible" updates.
*   **NG4 — Backporting fixes or cutting `1.9.2` for EOL Python `3.9`/`3.10`:** Python `3.9` and `3.10` are past EOL; commit `d74cb65` (`0600` credential-file permissions) will not be verified or shipped in a separate `1.9.2` release for those unsupported runtimes.
*   **NG5 — Full transitive closure in `INSTALL_REQUIRES`:** Unconditionally listing every transitive dependency in [`setup.py`](../../setup.py) is excluded; transitive packages are listed only as temporary CVE overrides.
*   **NG6 — Speculative upper bounds:** Default `<next-major` caps are excluded across direct and transitive dependencies unless a concrete, known incompatibility requires one.
*   **NG7 — Blocking PR builds on `pip-audit`:** `pip-audit` runs periodically (version bumps, pre-release checks, or on demand), not as a required gate on every PR. Already-published wheels and pre-existing user environments remain outside the reach of `setup.py` lower bounds; application lockfiles own runtime CVE remediation.
*   **NG8 — Deleting per-version `testing/constraints-<ver>.txt` placeholders:** Empty placeholder files remain committed for supported non-minimum Python versions.
*   **NG9 — Splitting immutable ADRs from a separate runbook file:** `docs/designs/` holds single living documents maintained with `/egm-drift`, rather than separate frozen design docs and duplicate runbooks.
*   **NG10 — Pre-release or free-threaded CPython builds:** Alphas, betas, release candidates, and free-threaded (`t`) builds are excluded unless explicitly added later.
*   **NG11 — Unrelated doc overhauls, public API parameter removal, and major tool upgrades:** Full modernization of [`docs/source/contributing.rst`](../source/contributing.rst) (e.g., old `master` references and legacy commit prefixes), removal of deprecated public API parameters (e.g., `auth_local_webserver`), PEP 517 `pyproject.toml` migration, and active dev-tool upgrades (`black==22.12.0`, `sphinx==4.5.0`) are deferred to separate PRs. *(Dead code, dead dependencies, and dead config files are explicitly **in scope** per `G6`.)*

## Open Questions

None. All policy, parity-checker, dead-code scope, SemVer, and initial baseline questions are resolved:

*   *Live test (`2026-12-02`):* Testing Candidate B in a clean Python `3.11.18` scratch venv (without `setuptools` or `six`) showed `google-auth-oauthlib==0.4.0`–`0.4.5` fail on import with `ModuleNotFoundError: No module named 'six'` at `google_auth_oauthlib/flow.py:69` when paired with `google-auth>=2.23.0`. Bumping to **`google-auth-oauthlib>=0.4.6`** (`2021-09-01`, first release without `six`) passed all 33 unit tests, passed an `InstalledAppFlow.from_client_config(...).authorization_url()` smoke check, and reported `No known vulnerabilities found` under `pip-audit`.
*   *`conda-forge` availability:* Per author direction, `conda-forge` feedstock alignment is handled asynchronously after PyPI release and does not block lower-bound updates.

## Critical User Journeys (CUJs)

### CUJ 1: Dropping an EOL Python Version

*   **Given:** A Python minor version (`<old>`) is no longer supported under the [Google Cloud Supported Python Versions policy](https://docs.cloud.google.com/python/docs/supported-python-versions), leaving `<new-min>` as the lowest supported version, and a maintainer has the target Python interpreters installed locally.
*   **When:** The maintainer follows the drop checklist in this document—updating `python_requires` and classifiers in [`setup.py`](../../setup.py), updating version lists and `DEFAULT_PYTHON_VERSION` in [`noxfile.py`](../../noxfile.py) and [`.readthedocs.yml`](../../.readthedocs.yml), deleting `testing/constraints-<old>.txt`, migrating and auditing minimum dependency pins into `testing/constraints-<new-min>.txt`, pruning expired transitive CVE overrides and required version-guard dead code, updating [`docs/source/changelog.rst`](../source/changelog.rst), and running local `nox` lint/unit/docs checks.
*   **Then:** `nox -s lint` passes lower-bound parity against `testing/constraints-<new-min>.txt`, `nox -s unit-<new-min>` installs all pinned lower bounds without `setuptools` and passes unit tests with resolved versions logged via `pip list` and `pip check`, `nox -s docs` passes with `-W`, and the updated metadata prevents pip on `<old>` Python environments from selecting the new release.

### CUJ 2: Adding a Newly Released Python Version

*   **Given:** A new standard (GIL) CPython final GA release (`<new>`, `X.Y.0`) is published, direct runtime dependencies and binary wheels are installable on `<new>`, and the maintainer has `python<new>` installed locally.
*   **When:** The maintainer adds `<new>` to [`setup.py`](../../setup.py) classifiers and [`noxfile.py`](../../noxfile.py) (`UNIT_TEST_PYTHON_VERSIONS` and `SYSTEM_TEST_PYTHON_VERSIONS` upper bound), creates a placeholder `testing/constraints-<new>.txt` file (populated only if a PEP 508 `python_version` marker introduces a new lower bound for `<new>`), checks compatibility against minimum bounds if a marker conflict arises, and runs `nox -s unit-<new>` and `nox -s lint` locally.
*   **Then:** The package builds and passes unit tests on `<new>` without source-build surprises, `testing/constraints-<new>.txt` exists so unconditional `-c` does not fail, and if a cross-version conflict required a `python_version` marker, both [`setup.py`](../../setup.py) and `testing/constraints-<new>.txt` document the marker and its `conda-forge` `noarch: python` impact.

### CUJ 3: Running a Periodic Minimum-Dependency CVE Audit

*   **Given:** A maintainer is performing a Python version update, preparing a release, or running a periodic security check on a branch with `uv` and `pip-audit` available locally.
*   **When:** The maintainer resolves the lowest allowed runtime-only dependency graph for `<min>` (and any distinct `python_version` marker branch) using `uv pip compile --resolution=lowest` into a temporary file or isolated environment, then runs `pip-audit` from an isolated runner excluding test, lint, and documentation dependencies.
*   **Then:** Any known CVE in direct *or* unpinned transitive lower bounds is surfaced (no false clean result from floating transitive installs). The maintainer resolves each finding by (a) raising the parent direct dependency floor first, (b) adding an annotated temporary `# Transitive CVE overrides` floor in [`setup.py`](../../setup.py) (plus `testing/constraints-<ver>.txt`) if upstream has not raised its floor, or (c) recording an explicit waived advisory ID with rationale and review trigger when no upstream fix exists.

### CUJ 4: Catching Lower-Bound Constraint Drift Locally

*   **Given:** A maintainer bumps a `>=` minimum bound or adds a new direct dependency / CVE override in [`setup.py`](../../setup.py) (or updates `python_requires` to a new `<min>`) without making the matching edit in `testing/constraints-<ver>.txt`.
*   **When:** The maintainer runs `nox -s lint` locally.
*   **Then:** The `google-cloud-testutils` `lower-bound-checker` step exits non-zero and prints the exact mismatched, missing, or extra package pins and target file paths so the maintainer corrects `testing/constraints-<ver>.txt` before committing or merging.

### CUJ 5: Installing on Supported vs. EOL Downstream Environments

*   **Given:** A new `pydata-google-auth` wheel and sdist are published to PyPI and mirrored to `conda-forge/pydata-google-auth-feedstock`.
*   **When:** A downstream user or library (such as `bigframes`) installs `pydata-google-auth` on a supported Python `3.11+` environment (including a fresh Python `3.12+` venv without `setuptools`), or on an older EOL Python `3.9`/`3.10` environment.
*   **Then:** On Python `3.11+`, installation succeeds without `setuptools`, pulls all explicitly used runtime packages (`google-auth[requests]`, `requests`, `google-auth-oauthlib`, `oauthlib`), and allows future compatible `google-auth` major releases (no `<3.0dev` cap). On EOL Python `3.9`/`3.10`, `pip` respects `Requires-Python: >=3.11` and retains the last compatible release (`1.9.1`), which stays un-yanked on PyPI.

### CUJ 6: Keeping the Living Design Document Synchronized

*   **Given:** Repository files (`setup.py`, `noxfile.py`, `testing/constraints-*.txt`, or release procedures) evolve over subsequent Python releases or after the future CI/CD and `release-please` designs land.
*   **When:** A maintainer periodically runs `/egm-drift` against this design document.
*   **Then:** Divergences between the documented policy/checklist and actual repository behavior are flagged and reconciled directly in this single file (while keeping current version numbers sourced from [`setup.py`](../../setup.py) rather than duplicating tables in prose).

## Technical Plan (Architecture)

The architecture treats [`setup.py`](../../setup.py) (dependency bounds and Python version metadata) as the repository's canonical metadata source. Three local maintainer workflows consume that source independently—fast offline parity checking via `nox -s lint`, constrained and latest-version unit tests via `nox -s unit-<ver>`, and periodic network-connected CVE audits via `uv` + `pip-audit`—while CircleCI and `release-please` remain separate deferred automation layers.

```mermaid
flowchart LR
    GCP["Google Cloud Policy (primary)"] --> Policy["docs/designs/python_version_policy.md (living)"]
    CPy["CPython devguide (context)"] --> Policy
    SPEC["SPEC 0 (contrasted, not used)"] -.-> Policy

    Setup["setup.py (INSTALL_REQUIRES, python_requires, classifiers)"] --> DistMeta["Installed dist metadata (importlib.metadata)"]

    Constraints["testing/constraints-min.txt (exact == pins)"] --> Lint["nox -s lint (lower-bound-checker)"]
    DistMeta --> Lint

    Constraints --> UnitMin["nox -s unit-min (pip -c, pip list, pip check)"]
    Placeholders["testing/constraints-other.txt (empty placeholders)"] --> UnitLatest["nox -s unit-other (latest deps)"]
    Setup --> UnitMin
    Setup --> UnitLatest

    Setup --> UV["Periodic: uv pip compile --resolution=lowest"]
    UV --> Audit["Isolated pip-audit (runtime deps only)"]
    Audit -. Bump parent or add CVE override .-> Setup

    Setup --> Dist["Build sdist and wheel for PyPI and conda-forge"]
    Lint -. Future design .-> CI["CI/CD redesign (deferred)"]
```

### 1. Python Version Lifecycle Policy and Authority Matrix

*   **Precedence rule:** The [Google Cloud Supported Python Versions policy](https://docs.cloud.google.com/python/docs/supported-python-versions) is the binding authority. The [CPython Release Schedule](https://devguide.python.org/versions/) provides supporting upstream release and EOL dates. If the two temporarily disagree, **Google Cloud's policy wins**.
*   **Why SPEC 0 is not used:** Scientific Python [SPEC 0](https://scientific-python.org/specs/spec-0000/) drops Python minor versions 36 months after release (roughly two years before CPython EOL). Downstream Google Cloud libraries such as `bigframes` (BigQuery DataFrames) support the full five-year Google Cloud lifecycle rather than SPEC 0; following SPEC 0 here would break those downstream installs prematurely.
*   **Cadence:** Updates happen on a best-effort **"as soon as possible"** basis, with no fixed deprecation-warning window and no binding calendar SLA.
*   **Target interpreter builds:** Standard final general-availability (GA) CPython `X.Y.0` builds with the GIL enabled. Alphas, betas, release candidates, and free-threaded (`t`) builds are excluded unless explicitly adopted later.

| Operation | Trigger Gate | Preconditions | SemVer / Commit / Changelog Rule |
| :--- | :--- | :--- | :--- |
| **Drop EOL Python (`<old>`)** | `<old>` is marked unsupported under Google Cloud's policy. | Verify `<new-min>` passes local `nox -s unit-<new-min>`, `lint`, and `docs`; prune dead code and expired CVE overrides. Never yank the last release supporting `<old>`. No security backports to `<old>`. | **Feature (`feat:`) minor bump (`1.X.0`)**, **not** a breaking change (aligns with Google Cloud policy; note historical `1.9.0` predated this rule). |
| **Add new Python (`<new>`)** | CPython `<new>.0` final GA is published. | Direct runtime dependencies (`google-auth`, `google-auth-oauthlib`, `requests`, `oauthlib`) and binary wheels for compiled transitives install cleanly on `<new>`; `python<new>` available locally. | **Feature (`feat:`) minor bump (`1.X.0`)** with entry in [`changelog.rst`](../source/changelog.rst). |
| **Raise dependency floor (CVE or compat)** | Periodic `pip-audit` identifies a vulnerable minimum, or Python bump requires newer release. | Verified installable at new floor on `<min>` (and any marker branch); `nox -s lint` and `nox -s unit-<min>` pass. | **Feature (`feat:`) minor bump (`1.X.0`)**, **not** a breaking change; note raised floors, CVE IDs, or removed overrides in [`changelog.rst`](../source/changelog.rst). |

*   **Definition of "installable":** A candidate minimum version counts as installable when:
    1.  It exists on **PyPI** (`conda-forge/pydata-google-auth-feedstock` synchronization is handled after release and does not block PyPI lower-bound updates).
    2.  Binary wheels exist for any compiled transitive dependencies (avoiding unexpected C/Rust compilation on end-user machines).
    3.  `nox -s unit-<min>` installs the constrained environment cleanly, `python -m pip check` exits `0`, and the unit test suite passes (with runtime imports verified in a clean venv without `setuptools`).
*   **Dead-code cleanup policy during Python drops:**
    *   *Included in updates:* `sys.version_info` branches for dropped versions, `python_version`-gated backport dependencies, `try/except ImportError` fallbacks for standard-library modules present in `<new-min>`, unused/dead dependencies, obsolete config files, and dead Python 2 / early-3 compatibility idioms (`# -*- coding: utf-8 -*-` headers, `IOError` / `socket.error` → `OSError`).
    *   *Excluded from routine version drops:* Removing deprecated public API parameters (such as `auth_local_webserver`).

### 2. Dependency Declarations, Transitive Overrides, and Upper-Bound Rules

#### Direct Runtime Import Inventory

Scanning every module in `pydata_google_auth/` (excluding `_version.py`) confirms exactly four direct third-party runtime packages plus one optional environment import:

| Package in `INSTALL_REQUIRES` | How Used in `pydata_google_auth/` | Baseline Status (`c0ec8aa`) | Target Status |
| :--- | :--- | :--- | :--- |
| `google-auth[requests] >= <min>` | `auth.py` lines 5–7, 10 (`google.auth`, `exceptions`, `oauth2.credentials`, `transport.requests`); `cache.py` lines 11–12, 54–57, 258–261 (`credentials`, `service_account`, `transport.requests`, `exceptions`). Extra ensures any future transport dependencies added by `google-auth` are pulled automatically. | Declared as `google-auth >=1.25.0, <3.0dev` (no `[requests]`, includes `<3.0dev`). | Declare `google-auth[requests] >= <min>` with **no upper bound**. |
| `requests >= <min>` | Required at runtime by `google.auth.transport.requests.Request()` in `auth.py` and `cache.py`. Explicit entry establishes a directly tested lower bound and maps directly to `conda-forge` (where PyPI extras are not expressed via `[requests]`). | Undeclared. | Declare `requests >= <min>` explicitly with **no upper bound**. |
| `google-auth-oauthlib >= <min>` | `auth.py` line 8 (`google_auth_oauthlib.flow`). | Declared as `google-auth-oauthlib >=0.4.0`. | Bump `<min>` per initial audit; **no upper bound**. |
| `oauthlib >= <min>` | `auth.py` line 9 (`oauthlib.oauth2.rfc6749.errors`, caught at line 404). | Undeclared. | Declare `oauthlib >= <min>` explicitly with **no upper bound**. |
| `google.colab` *(optional)* | `auth.py` line 168 (`from google.colab import auth` inside `try/except`). | Optional runtime import. | Remains undeclared / optional. |

Additionally, [`pydata_google_auth/cache.py`](../../pydata_google_auth/cache.py) must add explicit top-level imports for `google.auth.exceptions` and `google.auth.transport.requests` instead of relying on `__init__.py` importing `auth.py` first.

#### Initial Audit Baseline Snapshot (Frozen: `2026-12-02` — Candidate B)

Querying PyPI metadata and running `uv pip compile --resolution=lowest --no-build` + isolated `uvx pip-audit` on `2026-12-02` yielded the following baseline (re-verify against [`setup.py`](../../setup.py) on future bumps rather than treating this table as permanent):

*   **Historical `google-auth` milestones:** dropped `setuptools` in `2.4.0`, added `extra == "requests"` in `2.16.0` (`2023-01-09`), dropped `six` in `2.23.0`, dropped `cachetools` in `2.47.0`, and removed pure-Python `rsa` (switching to `cryptography`) in `2.49.1` (`2026-03-12`).
*   **Pre-bump baseline result:** `google-auth==1.25.0`, `google-auth-oauthlib==0.4.0`, `requests==2.20.0`, `oauthlib==3.0.0` reported **64 known vulnerabilities across 8 packages** (`certifi`, `idna`, `oauthlib`, `pyasn1`, `requests`, `rsa`, `setuptools`, `urllib3`) plus missing `[requests]` extra on `google-auth==1.25.0`.
*   **Selected initial floors (Candidate B — `No known vulnerabilities found` under `pip-audit` on Python `3.11`; binary wheels verified with `--no-build` on both Python `3.11` and `3.15`; 33/33 unit tests + `InstalledAppFlow.authorization_url()` smoke check passed in a clean Python `3.11.18` scratch venv with no `setuptools` or `six`; zero `python_version` markers required):**

| Category | Package Specifier in `setup.py` | Pin in `constraints-3.11.txt` | Release Date | Parent / Rationale & Removal Trigger |
| :--- | :--- | :--- | :--- | :--- |
| Direct | `google-auth[requests] >= 2.49.1` | `google-auth==2.49.1` | `2026-03-12` | First release removing `rsa` (already dropped `setuptools`, `six`, `cachetools`) and providing `[requests]`. Upper bound `<3.0dev` dropped. |
| Direct | `google-auth-oauthlib >= 0.4.6` | `google-auth-oauthlib==0.4.6` | `2021-09-01` | Direct import; `0.4.0`–`0.4.5` crash with `ModuleNotFoundError: No module named 'six'` once `google-auth` drops `six` (`2.23.0`). `0.4.6` is the first release without `six` (0 CVEs; 33/33 unit tests pass). |
| Direct | `requests >= 2.33.0` | `requests==2.33.0` | `2026-03-25` | Direct transport requirement (`google.auth.transport.requests`); fixes `PYSEC-2023-74`, `PYSEC-2026-1872`, `PYSEC-2026-1873`, `PYSEC-2026-2275`. |
| Direct | `oauthlib >= 4.0.1` | `oauthlib==4.0.1` | `2026-10-31` | Direct import (`auth.py:9`); fixes `PYSEC-2026-4114` (`4.0.0`) and `CVE-2026-49272` (`4.0.1`). |
| Transitive CVE override | `certifi >= 2026.10.18` | `certifi==2026.10.18` | `2026-10-18` | Parent: `requests`. Fixes `PYSEC-2023-135`, `PYSEC-2024-230`, `PYSEC-2026-4320`. Drop once `requests` requires `>=2026.10.18`. |
| Transitive CVE override | `cryptography >= 50.0.0` | `cryptography==50.0.0` | `2026-07-31` | Parent: `google-auth`. Fixes `PYSEC-2026-3552` (and 16 earlier advisories on `38.0.3`–`49.0.0`). Drop once `google-auth` requires `>=50.0.0`. |
| Transitive CVE override | `idna >= 3.15` | `idna==3.15` | `2026-05-12` | Parent: `requests`. Fixes `PYSEC-2024-60`, `PYSEC-2026-215`. Drop once `requests` requires `>=3.15`. |
| Transitive CVE override | `pyasn1 >= 0.6.5` | `pyasn1==0.6.5` | `2026-10-27` | Parent: `google-auth` (via `pyasn1-modules`). Fixes `PYSEC-2026-2263`, `PYSEC-2026-3455`–`3457`, `CVE-2026-119194`–`119197`. Drop once `pyasn1-modules` / `google-auth` requires `>=0.6.5`. |
| Transitive CVE override | `urllib3 >= 2.8.0` | `urllib3==2.8.0` | `2026-09-15` | Parent: `requests`. Fixes `PYSEC-2026-4177` (and 10 earlier advisories). Drop once `requests` requires `>=2.8.0`. |

*(Remaining unpinned transitive packages in the lowest resolved graph had zero advisories on `2026-12-02`: `cffi==2.0.0` on Python `3.11` / `2.1.0` on `3.15`, `charset-normalizer==2.0.0`, `pyasn1-modules==0.4.0`, `pycparser==2.20`, `requests-oauthlib==0.7.0`. Note: `requests-oauthlib==0.7.0` emits one harmless `DeprecationWarning: invalid escape sequence '\*'` in `oauth1_session.py:242`, and because four CVE fixes above were published in September–October 2026, pinned downstream environments older than those releases may backtrack to `1.9.1`; `conda-forge` feedstock alignment is handled post-release.)*

#### Upper-Bound Policy

*   **Rule:** Avoid upper bounds (`<next-major`, `<=`) across both direct and transitive dependencies wherever feasible.
*   **Immediate change:** Drop `<3.0dev` from `google-auth` in [`setup.py`](../../setup.py).
*   **Exception:** Add an upper cap *only* for a concrete, verified incompatibility, accompanied by a comment linking the upstream issue and describing when to remove it.

#### CVE-Only Transitive Overrides and `python_version` Markers

1.  **Raise parent direct dependencies first:** Before naming a transitive package in `INSTALL_REQUIRES`, check whether bumping `google-auth`, `google-auth-oauthlib`, `requests`, or `oauthlib` already enforces the patched transitive minimum.
2.  **Segmented temporary override block:** Only when upstream has not raised its floor, place the transitive dependency inside a clearly separated `# Transitive CVE overrides` section of `INSTALL_REQUIRES` in [`setup.py`](../../setup.py). Each entry requires a comment above it recording:
    *   CVE / GHSA identifier.
    *   Parent direct dependency pulling it in.
    *   Removal trigger (*remove once parent raises its floor to `>= X` or drops the dependency*).
3.  **Pruning:** During every Python version update or periodic audit, check whether each transitive override is still required by the direct dependencies at their declared floors and delete expired entries from both [`setup.py`](../../setup.py) and `testing/constraints-<ver>.txt`.
4.  **Cross-Python version conflicts (PEP 508 markers):** If supported Python versions require different minimum bounds for a dependency, split the entry using `; python_version < "3.X"` and `; python_version >= "3.X"` markers in [`setup.py`](../../setup.py).
5.  **Required inline comment reminders:** Both [`setup.py`](../../setup.py) (above `INSTALL_REQUIRES`) and the header of `testing/constraints-<ver>.txt` carry concise standalone `#` comment blocks reminding maintainers of three obligations whenever markers or transitive overrides change:
    *   Every Python version that activates a distinct `python_version` marker branch needs pinned entries in its own `testing/constraints-<ver>.txt` file (not just `testing/constraints-<min>.txt`).
    *   Adding `python_version` markers prevents `conda-forge/pydata-google-auth-feedstock` from expressing differing per-Python floors under pure `noarch: python` (the feedstock must adopt the higher floor globally or switch to per-Python build selectors).
    *   Adding a `python_version` marker or `!=` exclusion triggers migrating the `nox -s lint` parity check from `lower-bound-checker` to a marker-aware `packaging` helper (see §3 below).

### 3. Lower-Bound Parity Checking and Constrained `nox` Testing

#### Phase 1 (Adopted Now): `google-cloud-testutils` `lower-bound-checker`

Inspecting installed `google-cloud-testutils 1.7.1` (`.nox/system-3-11/.../test_utils/lower_bound_checker/lower_bound_checker.py`) establishes the exact contract:

*   **Invocation inside `nox -s lint`:**
    1.  Install `"google-cloud-testutils"` alongside `"flake8"` and `BLACK_VERSION`.
    2.  Install the local package metadata without pulling runtime dependencies: `pip install --no-deps -e .` (avoids executing `import setup` directly; `lower-bound-checker` reads `importlib.metadata.distribution("pydata-google-auth")`).
    3.  Compute `min_python` numerically from `UNIT_TEST_PYTHON_VERSIONS` (`min(UNIT_TEST_PYTHON_VERSIONS, key=lambda v: tuple(int(p) for p in v.split(".")))` — never lexicographic string sort, where `"3.9" > "3.11"`).
    4.  Execute: `lower-bound-checker check --package-name pydata-google-auth --constraints-file testing/constraints-<min_python>.txt`.
*   **Verified behaviors and formatting constraints (`google-cloud-testutils 1.7.1`):**
    *   *Extras stripped automatically:* `Requirement("google-auth[requests]>=X").name` yields `"google-auth"`, matching `google-auth==X` in `testing/constraints-<min>.txt`. Always **omit** `[requests]` inside constraint files because `pip -c` forbids extras.
    *   *Standalone comment lines only:* `_parse_requirements_file()` passes non-`#` lines directly to `packaging.requirements.Requirement(line)`, which raises `InvalidRequirement` on inline trailing `# comments` (e.g., `foo==1.0 # comment`). Place **every** comment on its own `# ...` line *above* the pin.
    *   *Exact canonical lowercase hyphenated names:* `lower-bound-checker` compares raw `req.name` strings without PEP 503 canonicalization (`google_auth` ≠ `google-auth`). Use identical lowercase hyphenated names in both [`setup.py`](../../setup.py) and `testing/constraints-<ver>.txt`.
    *   *Supported specifier forms only:* `_lower_bound()` accepts `foo==X`, `foo>=X`, and `foo>=X, <Y` (2 clauses max). It rejects `!=`, `<=`, `~=`, `>`, and 3+ specifier clauses with `IndeterminableLowerBound`.
    *   *Superset semantics (`.issuperset()`):* Extra pins in `testing/constraints-<min>.txt` (such as temporary test-only pins) are permitted, which means stale pins left behind after pruning a CVE override from [`setup.py`](../../setup.py) are **not** caught automatically—check for stale pins manually when pruning.
    *   *Do not run `lower-bound-checker update`:* Line 199 overwrites the target file with bare `name==version` lines, deleting all header and standalone comments. Update constraints files manually and verify with `check`.
    *   *Markers ignored completely:* Lines 163–166 never inspect `req.marker`. Any PEP 508 `python_version` marker places all branches into one set, failing against a single-version constraints file.

#### Phase 2 (Migration Trigger): Marker-Aware `packaging` Helper

If a future dependency update introduces a PEP 508 `python_version` marker (two distinct floors across supported Python versions) or a `!=` exclusion in [`setup.py`](../../setup.py), replace the `lower-bound-checker` call inside `nox -s lint` with a ~50-line repo-local helper using stdlib `importlib.metadata` + `packaging` (`Requirement`, `Version`, `canonicalize_name`):

*   For each version `<ver>` that defines a pinned constraints file (`<min>` and every version starting a new marker branch), filter `Requires-Dist` by `req.marker is None or req.marker.evaluate({"python_version": ver})`.
*   Strip extras, canonicalize names per PEP 503, accept `>=` combined with optional `<` or `!=`, strip inline `#` comments, and assert exact 1:1 parity (with an optional `# Test-only constraints` delimiter allowing test-tool pins) so stale removed CVE overrides fail lint.
*   Include unit tests covering missing pins, stale extra pins, mismatched versions, extras stripping, and disjoint `python_version` marker branches.

#### Per-Version Constraints Placeholders and `nox` Test Sessions

*   **Retain placeholder files:** Keep `testing/constraints-3.11.txt` (pinned) alongside empty placeholder files `testing/constraints-3.12.txt`..`3.15.txt`. Because [`noxfile.py`](../../noxfile.py) passes `-c testing/constraints-{session.python}.txt` unconditionally in `default()` and `system()`, adding Python `3.16` requires creating `testing/constraints-3.16.txt` (failing fast if forgotten), and dropping an EOL version deletes its file. Adding a single standalone `#` comment line to empty placeholders clarifies they are intentionally unconstrained without breaking `pip -c`.
*   **Resolved environment observability:** Add `python -m pip list` and `python -m pip check` inside `default(session)` immediately after installing `-e .` so local and future CI logs record every resolved package version and fail on broken metadata.
*   **Test-matrix boundaries and local caveats:**
    *   `unit-<min>` runs against pinned lower bounds (`testing/constraints-<min>.txt`); higher versions (`3.12`–`3.15`) run against latest compatible PyPI versions. Latest dependencies on `<min>` and minimum dependencies on `<max>` are not run automatically by the single `unit` session unless run manually without constraints / with `-c`.
    *   `default(session)` applies `-c` to both test tools (`pyfakefs`, `pytest`, `pytest-cov`) and `-e .`. If a transitive runtime pin ever conflicts with a test tool version, note the constraint in the file header comment.
    *   Unit tests ([`tests/unit/test_auth.py`](../../tests/unit/test_auth.py)) mock most `google.auth` calls under `--fail-under=60`, so `unit-<min>` proves installability, importability, and mocked behavior rather than live interactive OAuth flows.
    *   Because `nox.options.error_on_missing_interpreters = True` and `nox.options.sessions` includes file-mutating `blacken` and credential-dependent `system`, maintainers should invoke targeted sessions (e.g., `nox -s lint`, `nox -s unit-3.11`, `nox -s docs`, or `--no-error-on-missing-interpreters`) rather than bare `nox`.
    *   Remove the dead `--cov-config=.coveragerc` flag from `default()` (line 105) and `system()` (line 164), as `.coveragerc` does not exist in the repo (in scope under §5).

### 4. Periodic Minimum-Dependency CVE Audit (`uv` + `pip-audit`)

Because `testing/constraints-<min>.txt` pins only direct dependencies and explicit CVE overrides, `pip install -e . -c testing/constraints-<min>.txt` leaves every other transitive dependency floating at its latest PyPI release. A periodic audit therefore separates **lowest-graph resolution** from **isolated vulnerability scanning**:

```text
Stage 1 (Resolve true lowest runtime tree — binary wheels only, no test/lint/doc tools):
  uv pip compile --resolution=lowest --no-build --python-version <min> setup.py \
      -o <temp-dir>/lowest-<min>.txt

Stage 2 (Isolated vulnerability scan — default PyPI advisory DB, does not audit pip-audit itself):
  uvx pip-audit -r <temp-dir>/lowest-<min>.txt --no-deps --disable-pip --desc \
      [--ignore-vuln <ID> ...]
```

*(Note: `--no-build` avoids falling back to unbuildable legacy source tarballs when probing unpinned minimums, such as `oauthlib==0.0.1`. Default `--vulnerability-service pypi` and `--vulnerability-service osv` returned identical outputs on `2026-12-02`; use default `pypi` unless checking an OSV-only advisory.)*

*Repeat for any Python version `<ver>` that activates a distinct PEP 508 `python_version` marker branch (passing `--python-version <ver>`).*

*   **When to run:** Periodically (non-blocking)—during every Python drop/addition, when changing runtime dependencies, before cutting a release, or on an ad-hoc periodic security sweep. Never as a blocking check on unrelated PRs.
*   **Triage flow for each reported advisory:**
    1.  Check whether a newer release of the parent direct dependency (`google-auth`, `google-auth-oauthlib`, `requests`, `oauthlib`) raises the transitive floor to a patched version (or drops the vulnerable package). If so, raise the direct dependency floor.
    2.  If no direct dependency bump clears it and a patched transitive release exists, add a temporary entry under `# Transitive CVE overrides` in [`setup.py`](../../setup.py) (using `python_version` markers if a conflict exists across supported Pythons) and mirror the exact pin in `testing/constraints-<ver>.txt`.
    3.  If **no upstream fix exists** or the vulnerable code path is provably unreachable, pass `--ignore-vuln <ID>` and record a waiver comment block in the relevant `testing/constraints-<ver>.txt` header with five fields: `ID`, `Package==Version`, `Justification`, `Date Added (YYYY-MM-DD)`, and `Review Trigger` (e.g., *re-check next Python bump or when upstream publishes fix*). *(Candidate B currently needs zero waivers.)*
*   **Note on immutable bounds:** Lower bounds only affect new releases installed into pre-populated environments, locked resolvers, or lowest-resolution test runs; fresh `pip install` already pulls latest compatible packages, and published PyPI wheels are immutable. Application lockfiles and scanners remain responsible for runtime CVE remediation.

### 5. Dead Code, Dead Dependencies, and Dead Config Cleanup

Verified via repository-wide `git grep` (zero remaining usages):

*   **Dead unreferenced requirement files:** Delete [`requirements.txt`](../../requirements.txt), [`requirements-dev.txt`](../../requirements-dev.txt), and [`ci/requirements-conda.txt`](../../ci/requirements-conda.txt) (zero references in `setup.py`, `noxfile.py`, `.circleci/config.yml`, or `.readthedocs.yml`; removing `ci/requirements-conda.txt` eliminates the empty `ci/` directory).
*   **Dead docs dependency:** Remove unused, archived `recommonmark` from [`docs/requirements-docs.txt`](../requirements-docs.txt) line 12 (`conf.py` uses `source_suffix = ".rst"` only).
*   **Deprecated `setup.py` argument:** Remove deprecated `test_suite="tests"` from [`setup.py`](../../setup.py) (line 47), and open `README.rst` relative to `__file__` with explicit `encoding="utf-8"`.
*   **Dead `synthtool` leftovers in [`noxfile.py`](../../noxfile.py):** Remove `# 'docfx'` comment (line 33), nonexistent `--cov-config=.coveragerc` flags (lines 105 and 164), dead `tests/system.py` check (line 125; only `tests/system/` exists), unused `GOOGLE_API_USE_CLIENT_CERTIFICATE` / `pyopenssl` branch (lines 131–133), unused `session.install("--pre", "grpcio")` (lines 141–142), and unused `"google-cloud-testutils"` in `system()` (line 150; moved to `lint()` for `lower-bound-checker`).
*   **Dead CI/linter config:** Delete [`.stickler.yml`](../../.stickler.yml) (defunct Stickler CI referencing nonexistent `./pyproject.toml`). Merge `[flake8] ignore = E731` from [`setup.cfg`](../../setup.cfg) into [`.flake8`](../../.flake8), drop unused `[isort]` (never invoked), and delete the now-empty [`setup.cfg`](../../setup.cfg) (also dropping redundant `--append-config .flake8` in `noxfile.py:61` since `flake8` reads `.flake8` automatically).
*   **Obsolete Python 2 / early-3 compatibility idioms:**
    *   Remove redundant `# -*- coding: utf-8 -*-` headers in `setup.py:2`, `noxfile.py:1`, `docs/source/conf.py:1`, `tests/unit/test_auth.py:1`, and `tests/unit/test_webserver.py:1`.
    *   Replace `IOError` aliases with `OSError` in `pydata_google_auth/auth.py:232` and `pydata_google_auth/cache.py:85, 236, 244`.
    *   Replace `socket.error` aliases with `OSError` in `pydata_google_auth/_webserver.py:32` and `tests/unit/test_webserver.py:33, 45`.
*   *(Kept out of scope in `NG11` because they are active upgrades/public API rather than dead code: `auth_local_webserver`, PEP 517 `pyproject.toml` migration, `black==22.12.0` upgrade, `sphinx==4.5.0` upgrade, and full `contributing.rst` rewrite.)*

### 6. Living Documentation Architecture and Canonical File Inventory

*   **Location and format:** One living GitHub-Flavored Markdown document at `docs/designs/python_version_policy.md` (no date prefix, since it is a living document rather than a frozen point-in-time RFC), indexed by `docs/designs/README.md` (which states the living-doc contract and `/egm-drift` cadence). Kept outside `docs/source/` (`source_suffix = ".rst"`, built with `sphinx-build -W`) and excluded from [`MANIFEST.in`](../../MANIFEST.in), so it has zero Sphinx or sdist side effects.
*   **Preventing prose drift:** Living sections use `<min>`, `<max>`, `<old>`, and `<new>` placeholders linking to [`setup.py`](../../setup.py) and external URLs rather than copying EOL dates or version tables. One-time bootstrap context from commit `c0ec8aa` (dated `2026-12-02`, including the already-completed `# Generated by synthtool. DO NOT EDIT!` removal) stays clearly labeled as bootstrap history so `/egm-drift` distinguishes completed rollout notes from standing rules.
*   **Link-style rule:** Use **relative paths** inside GitHub-rendered `.md` files (`CONTRIBUTING.md`, `release-procedure.md`, `docs/designs/*.md`) so links work on branches and forks. Use **full HTTPS GitHub `main` URLs** (`https://github.com/pydata/pydata-google-auth/blob/main/...`) inside Sphinx `.rst` files (`docs/source/contributing.rst`, `docs/source/install.rst`) so links do not 404 on Read the Docs.

#### Canonical File Inventory

| File | Controls | Updated When | Local Verification |
| :--- | :--- | :--- | :--- |
| [`setup.py`](../../setup.py) | `python_requires`, Python classifiers, `INSTALL_REQUIRES` (direct deps + CVE overrides + markers) | Python add/drop; dependency or CVE floor bump | `nox -s lint`, `nox -s unit-<min>`, wheel/sdist build |
| [`noxfile.py`](../../noxfile.py) | `DEFAULT_PYTHON_VERSION` (`<min>`), `UNIT_TEST_PYTHON_VERSIONS`, `SYSTEM_TEST_PYTHON_VERSIONS` (`[<min>, <max>]`), `lint` parity check | Python add/drop; checker migration | `nox -s lint`, `nox -s unit-<ver>` |
| `testing/constraints-<min>.txt` *(plus marker branches)* | Exact `==` lower-bound pins (standalone `#` comments only; no `[requests]` extra) | Python drop; dependency or CVE floor bump; marker split | `nox -s lint` (`lower-bound-checker`), `nox -s unit-<min>` |
| `testing/constraints-<other>.txt` | Empty placeholder files for non-minimum supported Pythons | Python add (create) / drop (delete) | `nox -s unit-<other>` (unconditional `-c` checks existence) |
| [`.readthedocs.yml`](../../.readthedocs.yml) | `build.tools.python` (currently `"3.11"`; watch `sphinx==4.5.0` compat on 3.13+) | Python drop when RTD floor reaches EOL | `nox -s docs` (`sphinx-build -W`) |
| [`docs/source/changelog.rst`](../source/changelog.rst) | User-visible release notes (drops, additions, floor bumps) | Every user-visible change / release | `nox -s docs` |
| [`docs/source/install.rst`](../source/install.rst) | Brief user-facing `Supported Python Versions` note (links to Google Cloud policy, no static table) | Policy change only | `nox -s docs` |
| [`CONTRIBUTING.md`](../../CONTRIBUTING.md) & [`docs/source/contributing.rst`](../source/contributing.rst) | Hub links to maintainer docs (`http://` → `https://` in `CONTRIBUTING.md`) | New maintainer doc added | `nox -s docs` (for `.rst`) |
| [`release-procedure.md`](../../release-procedure.md) | Release steps (fixed Markdown link on line 30, link to this doc, feedstock reminder) | Release workflow change | Manual link check |
| [`.circleci/config.yml`](../../.circleci/config.yml) *(deferred)* | CircleCI job definitions (still uses deprecated `thekevjames/nox`) | Replaced in future CI/CD design | Deferred |
| `conda-forge/pydata-google-auth-feedstock` *(external)* | Conda recipe `python` bounds, runtime deps (`requests` explicit), `noarch: python` vs. selectors | Every release with version or dependency changes | Conda-forge feedstock CI |

#### Cross-Check Checklist (Living Runbook Summary)

1.  **Adding `<new>`:** Verify CPython `<new>.0` GA and upstream wheels → add classifier in `setup.py` → add `<new>` to `UNIT_TEST_PYTHON_VERSIONS` and `SYSTEM_TEST_PYTHON_VERSIONS` upper bound in `noxfile.py` → create placeholder `testing/constraints-<new>.txt` → if cross-version conflict arises, add PEP 508 markers (plus comments and Phase 2 checker migration) → run `nox -s unit-<new>` and `nox -s lint` → update `changelog.rst`.
2.  **Dropping `<old>` → `<new-min>`:** Verify `<old>` unsupported on Google Cloud policy → update `python_requires` and classifiers in `setup.py` → update `DEFAULT_PYTHON_VERSION`, `UNIT_TEST_PYTHON_VERSIONS`, and `SYSTEM_TEST_PYTHON_VERSIONS` in `noxfile.py` → update `.readthedocs.yml` if needed → delete `testing/constraints-<old>.txt` and populate `testing/constraints-<new-min>.txt` → run periodic `uv` lowest + `pip-audit` check, prune expired transitive overrides and stale pins → remove required version-guard dead code → run `nox -s lint`, `nox -s unit-<new-min>`, `nox -s docs` → update `changelog.rst` (never yank prior release supporting `<old>`).
3.  **Post-release:** Follow [`release-procedure.md`](../../release-procedure.md) to publish to PyPI and mirror version/dependency changes (noting any `python_version` marker impact on `noarch: python`) to `conda-forge/pydata-google-auth-feedstock`.

### 7. Deferred Interfaces (Future Designs)

*   **Future CI/CD design (`NG1`):** Replacing deprecated `thekevjames/nox` with per-version official images (`cimg/python:3.X` or `python:3.X-slim`) requires decoupling `cover` in [`noxfile.py`](../../noxfile.py) (line 172) from `DEFAULT_PYTHON_VERSION` (`"3.11"`), since jobs currently invoke `nox -s unit-3.XX cover`. That design can also wire `nox -s docs`, add wheel caches, convert CircleCI jobs to a matrix, update GitHub branch-protection required checks, and schedule periodic `uv` + `pip-audit` alerts—without changing any policy or `setup.py` convention defined here.
*   **Future `release-please` design (`NG2`):** Package versioning changes and `release-please` automation are independent of this design and handled separately.

## Alternatives Considered

### Alternative 1: Scientific Python SPEC 0 (36-Month Python Window)

*   **Pros:** Drops older Python versions roughly two years earlier than CPython EOL, aligning with `numpy`, `scipy`, and `pandas` release windows.
*   **Cons:** Forces dropping Python versions still supported by Google Cloud client libraries and downstream consumers.
*   **Reason for Rejection:** Rejected by author: downstream consumers such as `bigframes` do not follow SPEC 0 and require compatibility across Google Cloud's full supported (non-EOL) Python window.

### Alternative 2: Treating `devguide.python.org/versions/` as Primary Over Google Cloud Policy

*   **Pros:** Tracks upstream CPython status directly without waiting for Google Cloud documentation updates.
*   **Cons:** Diverges from Google Cloud client libraries if Google Cloud extends or schedules a transition slightly differently from the CPython calendar.
*   **Reason for Rejection:** Rejected by author: Google Cloud's supported Python versions policy wins whenever the two sources temporarily disagree; `devguide.python.org/versions/` provides supporting context only.

### Alternative 3: Fixed Deprecation Window or Binding Calendar SLA for EOL Drops

*   **Pros:** Gives downstream maintainers predictable advance warnings and fixed migration dates.
*   **Cons:** Adds release-process bureaucracy and warning churn for a low-velocity six-module library whose cutoff dates already follow public upstream EOL schedules.
*   **Reason for Rejection:** Rejected by author: updates happen on a best-effort "as soon as possible" basis without fixed deprecation windows or binding SLAs.

### Alternative 4: Labeling EOL Python Drops and Dependency Floor Raises as Breaking Changes

*   **Pros:** Signals stricter caution in release notes and matches the older `1.9.0` changelog wording.
*   **Cons:** Conflicts with Google Cloud Python library conventions (`feat:` minor bump) and risks implying a SemVer major (`2.0.0`) bump is needed even though `Requires-Python` keeps EOL environments on earlier releases.
*   **Reason for Rejection:** Rejected by author: updating supported Python versions or minimum dependency bounds is treated as a `feat:` minor bump (`1.X.0`), not a breaking change, aligning with Google Cloud policies.

### Alternative 5: Cutting a Pre-Drop `1.9.2` Patch Release for EOL Python `3.9`/`3.10` (`d74cb65`)

*   **Pros:** Delivers commit `d74cb65` (`0600` credential-file permissions) to users still running Python `3.9` or `3.10`.
*   **Cons:** Requires maintaining, verifying, and cutting a separate release against interpreters that are already past EOL and no longer receive security patches.
*   **Reason for Rejection:** Rejected by author: Python `3.9` and `3.10` are far out of date and not worth the effort to verify fixes on unsupported versions.

### Alternative 6: Full Transitive Dependency Closure in `setup.py` `INSTALL_REQUIRES`

*   **Pros:** Forces explicit lower bounds on every package in the dependency graph (~12–15 packages), matching what `uv pip compile` resolves.
*   **Cons:** Permanently couples published package metadata to upstream internals (`google-auth` / `requests`), causes orphan packages when upstream drops a dependency, amplifies solver conflicts and `conda-forge` maintenance churn, and increases `pip` backtracking onto older `pydata-google-auth` releases.
*   **Reason for Rejection:** Rejected by author: narrowed to direct dependencies plus temporary, annotated transitive overrides only where needed to avoid a known CVE.

### Alternative 7: Direct CVE Floors Only — No Transitive Overrides (Candidate C)

*   **Pros:** Minimal `INSTALL_REQUIRES` (4 entries only), lowest downstream solver-conflict risk, smallest `conda-forge` mirroring surface. Fresh `pip install` already resolves latest compatible transitive releases.
*   **Cons:** Pre-populated environments holding older pinned transitive packages are not forced to upgrade past known CVEs, and `uv --resolution=lowest` + `pip-audit` continues flagging vulnerable minimums in `certifi`, `cryptography`, `idna`, `pyasn1`, and `urllib3`.
*   **Reason for Rejection:** Rejected by author: adopted Candidate B so lowest-resolvable environments clear all reported advisories (`0` known vulnerabilities under `pip-audit`).

### Alternative 8: Lower `google-auth[requests] >= 2.16.0` with `rsa >= 4.7` (Candidate A)

*   **Pros:** Supports a wider `google-auth` range (`2.16.0`, released `2023-01-09`, through `2.48.x`) without imposing a `cryptography >= 50.0.0` floor; also passed `pip-audit` with `0` known vulnerabilities under both PyPI and OSV.
*   **Cons:** Adding `rsa >= 4.7` forces installing pure-Python `rsa` as an orphan dependency for every user on `google-auth >= 2.49.1` (which removed `rsa`), still pulls legacy `six` and `cachetools` at the lower bound, and leaves `cryptography` unbounded for users on `google-auth >= 2.48.0`.
*   **Reason for Rejection:** Rejected by author: selected Candidate B (`google-auth[requests] >= 2.49.1` + `cryptography >= 50.0.0`) to eliminate orphan `rsa`, legacy `six`, and `cachetools` while bounding `cryptography` against known CVEs.

### Alternative 9: Keeping `google-auth-oauthlib >= 0.4.0`–`0.4.5`

*   **Pros:** Preserves the existing `0.4.0` (`2019-06-10`) lower bound; `pip-audit` reports zero CVEs against `0.4.0`.
*   **Cons:** Live testing in a clean Python `3.11.18` scratch venv proved `0.4.0`–`0.4.5` import `six.moves.input` (`google_auth_oauthlib/flow.py:69`) without declaring `six` as a dependency, crashing with `ModuleNotFoundError: No module named 'six'` when paired with `google-auth >= 2.23.0` (`2.49.1`).
*   **Reason for Rejection:** Eliminated by empirical test failure; raised floor to `google-auth-oauthlib >= 0.4.6` (`2021-09-01`), the first release removing `six` (verified 33/33 unit tests passing and 0 CVEs).

### Alternative 10: Declaring Only `google-auth[requests]` or Only Explicit `requests`

*   **Pros:** One fewer line in `INSTALL_REQUIRES`.
*   **Cons:** Declaring only `google-auth[requests]` leaves `requests`'s minimum entirely up to `google-auth`'s own floor (`2.30.0`, vulnerable to `PYSEC-2026-2275`) and drops direct `requests` visibility for `conda-forge`. Declaring only `requests` drops any future dependencies `google-auth` might add to its `[requests]` extra.
*   **Reason for Rejection:** Rejected by author: declare *both* `google-auth[requests]` (to inherit future transport extras) and explicit `requests >= 2.33.0` (to test and enforce a direct lower bound).

### Alternative 11: Keeping Speculative Upper Version Bounds (`<3.0dev` on `google-auth`)

*   **Pros:** Shields existing released wheels automatically if a future `google-auth 3.0` introduces breaking API changes.
*   **Cons:** Blocks downstream environments from upgrading to a new major release even when `pydata-google-auth`'s small API surface stays compatible, causing resolver conflicts until a new `pydata-google-auth` release ships.
*   **Reason for Rejection:** Rejected by author: avoid upper bounds wherever feasible across direct and transitive dependencies, and drop `<3.0dev` on `google-auth` immediately. Restrict upper caps to concrete, verified incompatibilities.

### Alternative 12: Single Flat Floor Ignoring Cross-Python Conflicts (Omitting PEP 508 Markers)

*   **Pros:** Keeps `lower-bound-checker` sufficient permanently, uses only one pinned constraints file (`testing/constraints-<min>.txt`), and keeps `conda-forge` compatible with pure `noarch: python`.
*   **Cons:** Cannot express disjoint compatibility ranges when two supported Python versions have no single dependency version working on both, and forces older Python environments onto higher floors than needed.
*   **Reason for Rejection:** Rejected by author: allow PEP 508 `python_version` markers when minimum floors conflict across supported Python versions, documenting marker-branch constraint files and `conda-forge` impacts inline.

### Alternative 13: Using `pip-check` for Vulnerability Scanning

*   **Pros:** Familiar CLI name.
*   **Cons:** `pip-check` wraps `pip list --outdated` (reports newer versions only), and built-in `pip check` validates dependency resolution only; neither queries CVE/advisory databases.
*   **Reason for Rejection:** Rejected by author: replaced with `pip-audit` after confirming `pip-check` does not scan for vulnerabilities.

### Alternative 14: Running `pip-audit` as a Blocking Check on Every PR

*   **Pros:** Surfaces newly disclosed advisories on the first PR after disclosure.
*   **Cons:** Fails unrelated bugfix or documentation PRs whenever an upstream advisory drops or PyPI/OSV experiences a network outage.
*   **Reason for Rejection:** Rejected by author: run `pip-audit` periodically (during Python bumps, dependency updates, pre-release checks, or on demand) rather than on every change.

### Alternative 15: Manual-Only Review of Lower-Bound Constraints Parity

*   **Pros:** Zero extra dependencies or steps in `nox -s lint`.
*   **Cons:** Silent drift occurs whenever `setup.py` changes without updating `testing/constraints-<min>.txt`, leaving `nox -s unit-<min>` testing wrong or latest versions.
*   **Reason for Rejection:** Rejected by author: enforce parity automatically in `nox -s lint`.

### Alternative 16: Building a Repo-Local Marker-Aware `packaging` Checker from Day One

*   **Pros:** Evaluates PEP 508 `python_version` markers, supports `!=` clauses and inline `#` comments, normalizes PEP 503 names, catches stale leftover pins after removing CVE overrides, and avoids installing `google-cloud-testutils` in `lint`.
*   **Cons:** Introduces ~50 lines of repository-owned checker code plus unit tests right now even though Candidate B requires **zero** `python_version` markers or `!=` clauses, and diverges from Google Cloud's shared `lower-bound-checker` convention.
*   **Reason for Rejection:** Rejected by author for Phase 1: reuse `google-cloud-testutils` `lower-bound-checker` now, and migrate to the marker-aware `packaging` helper (Phase 2) only if a `python_version` marker or `!=` exclusion is introduced later.

### Alternative 17: Replacing Checked-In Constraints Files with Ephemeral Runtime Derivation (`uv --resolution lowest-direct`)

*   **Pros:** Eliminates duplicate checked-in constraint files and any parity linter altogether.
*   **Cons:** Requires `uv` for standard `nox -s unit-<min>` runs, hides exact pinned versions from git diffs and plain `pip -c` invocations, and departs from Google Cloud Python repo conventions.
*   **Reason for Rejection:** Rejected by author: superseded by retaining checked-in `testing/constraints-<ver>.txt` files verified by `google-cloud-testutils` `lower-bound-checker` (while still using `uv --resolution=lowest` for periodic `pip-audit` passes).

### Alternative 18: Deleting Empty Per-Version `testing/constraints-<ver>.txt` Placeholders

*   **Pros:** Eliminates 4 empty files (`3.12`–`3.15`) and avoids creating/deleting placeholders during Python bumps.
*   **Cons:** Removes the fail-fast file check in `noxfile.py` when adding a Python version, requires conditional `-c` logic, and departs from the existing repository convention of ready-made per-version constraint files.
*   **Reason for Rejection:** Rejected by author: keep per-version placeholder files in `testing/` and document creating/deleting them in the update checklist.

### Alternative 19: Retaining `# Generated by synthtool. DO NOT EDIT!` in `noxfile.py`

*   **Pros:** Zero diff on the header line.
*   **Cons:** Misleads maintainers into thinking `noxfile.py` is overwritten by an external code generator when `synthtool` is not used on this repository.
*   **Reason for Rejection:** Rejected by author: already removed in commit `c0ec8aa` (alongside remaining dead `synthtool` leftovers slated for removal in this design).

### Alternative 20: Bundling CircleCI / CI-CD Redesign into This Design

*   **Pros:** Immediately fixes `unit-3.14` and `unit-3.15` failures on the deprecated `thekevjames/nox` Docker image and wires scheduled CI audit jobs.
*   **Cons:** Significantly expands scope and review surface beyond version policy, dependency floors, and local `nox` enforcement.
*   **Reason for Rejection:** Rejected by author: CircleCI/CI-CD replacement is deferred to a separate design; maintainers test Python `3.14` and `3.15` locally in the interim.

### Alternative 21: Blocking PyPI Lower-Bound Releases on Pre-Release `conda-forge` Availability

*   **Pros:** Prevents temporary lag between a PyPI release and its `conda-forge` feedstock update.
*   **Cons:** Holds up security-motivated PyPI lower-bound bumps whenever `conda-forge` trails a recent upstream PyPI release (such as `oauthlib==4.0.1` or `pyasn1==0.6.5`).
*   **Reason for Rejection:** Rejected by author: `conda-forge` alignment is resolved after release and does not block PyPI lower-bound updates.

### Alternative 22: Splitting an Immutable `docs/designs/` ADR from a Separate Living Runbook

*   **Pros:** Keeps original decision context frozen while allowing in-place checklist edits in `docs/python-version-policy.md`.
*   **Cons:** Splits a small repository's maintainer guide across two files with overlapping content and cross-link overhead.
*   **Reason for Rejection:** Rejected by author: maintain a single living design document under `docs/designs/`, kept synchronized with the codebase via periodic `/egm-drift` runs.

### Alternative 23: Adding a Repository-Wide `SITEMAP.md` Index

*   **Pros:** Centralizes links to every file across the repository in one Markdown table.
*   **Cons:** Duplicates Sphinx's `docs/source/index.rst` toctree and drifts easily without CI checks.
*   **Reason for Rejection:** Not selected (structural review finding): with ~59 tracked files, Sphinx [`docs/source/index.rst`](../source/index.rst) plus `docs/designs/README.md` provide sufficient discovery without a separate `SITEMAP.md`.

--------------------------------------------------------------------------------

## Non-Functional Requirements

*   **Security & Privacy:**
    *   Minimum dependency floors clear all 64 known advisories found in the `c0ec8aa` baseline (`0` vulnerabilities reported under `pip-audit` on `2026-12-02` for Candidate B).
    *   No credentials, tokens, or OAuth client secrets are added or modified by this design.
    *   Published PyPI wheels are immutable and fresh `pip install` already selects the latest compatible versions; `setup.py` lower bounds only affect pre-populated environments, locked downstream resolvers, and lowest-resolution installs. Application lockfiles and scanners remain the primary runtime vulnerability control.
    *   Periodic `pip-audit` runs against a compiled runtime-only requirements file via an isolated tool runner (`uvx pip-audit --no-deps --disable-pip`), preventing dev dependencies or `pip-audit` itself from distorting results.
*   **Performance & Tooling Overhead:**
    *   `nox -s lint` installs `google-cloud-testutils` (`click`, `google-auth`, `packaging`) and runs `pip install --no-deps -e .` plus `lower-bound-checker check`. Once the virtualenv is cached, execution adds under a second.
    *   Periodic `uv pip compile --resolution=lowest --no-build` resolved in ~130–490 ms locally; `uvx pip-audit` runs out of band during updates and never adds latency to unrelated PRs.
*   **Rollout & Rollback:**
    *   `python_requires=">=3.11"` ships together with the updated metadata so EOL Python `3.9`/`3.10` installers stay pinned to `1.9.1`. Never yank `1.9.1` (the last release supporting Python `3.9`/`3.10`).
    *   Because four CVE-driven lower bounds in Candidate B (`oauthlib==4.0.1`, `pyasn1==0.6.5`, `certifi==2026.10.18`, `urllib3==2.8.0`) were published in September–October 2026, downstream environments locked to older releases may backtrack to `1.9.1`. If a published release breaks resolution in a critical consumer (such as `bigframes`), PyPI forbids overwriting existing releases: yank the affected release *only* if it is uninstallable/broken, publish a follow-up release relaxing the conflicting bound, and mirror the update to `conda-forge/pydata-google-auth-feedstock`.

--------------------------------------------------------------------------------

### Additional Resources

*   [Google Cloud Supported Python Versions](https://docs.cloud.google.com/python/docs/supported-python-versions) *(authoritative policy)*
*   [CPython Release Schedule (`devguide.python.org`)](https://devguide.python.org/versions/) *(upstream EOL calendar context)*
*   [Scientific Python SPEC 0](https://scientific-python.org/specs/spec-0000/) *(contrasted policy, not followed)*
*   [`google-cloud-testutils` (`lower-bound-checker`)](https://github.com/googleapis/google-cloud-python/tree/main/packages/google-cloud-testutils)
*   [`pip-audit` (PyPA)](https://pypi.org/project/pip-audit/)
*   Repository files: [`setup.py`](../../setup.py), [`noxfile.py`](../../noxfile.py), [`release-procedure.md`](../../release-procedure.md), [`CONTRIBUTING.md`](../../CONTRIBUTING.md), [`docs/source/install.rst`](../source/install.rst), [`docs/source/contributing.rst`](../source/contributing.rst), [`docs/source/changelog.rst`](../source/changelog.rst)

### Future Improvements

*   **CI/CD redesign (`NG1`):** Replace deprecated `thekevjames/nox` with pinned official per-version Python images (`cimg/python:3.X` or `python:3.X-slim`), decouple `cover` from `DEFAULT_PYTHON_VERSION`, parameterize unit jobs via a matrix, add wheel caches, wire `nox -s docs` and packaging metadata checks, update GitHub required status checks, and add an optional weekly scheduled `uv` + `pip-audit` job.
*   **`release-please` automation (`NG2`):** Automate version bumps and changelog entries via `release-please`.
*   **Packaging and dev-tool modernization (`NG11`):** Migrate static metadata from `setup.py` to PEP 621 `pyproject.toml` (readable with Python `3.11+` stdlib `tomllib`), replace deprecated `python setup.py check` / `python setup.py sdist bdist_wheel` with `python -m build` and `twine check`, and upgrade `black==22.12.0` and `sphinx==4.5.0` (before `.readthedocs.yml` moves to Python `3.13+`, where `imghdr` is removed).
*   **Contributing guide cleanup:** Update stale `master` branch links, `ENH:`/`BUG:` commit prefixes, unused package names, `tests/system.py`, and `doc/source/changelog.rst` typo in [`docs/source/contributing.rst`](../source/contributing.rst) (plus `pypdata-google-auth` typo in [`docs/source/index.rst`](../source/index.rst)).
*   **Orthogonal test matrix corners:** Add separate runs for `(min Python, latest deps)` and `(max Python, min deps)` so both extremes of the `(Python, dependency)` rectangle are exercised automatically.
*   **Phase 2 marker-aware parity checker:** Triggered automatically if a future bump adds a PEP 508 `python_version` marker or `!=` exclusion to `setup.py` (also adds stale-pin detection).

--------------------------------------------------------------------------------

## Detailed Implementation Plan

All changes below build on top of commit `c0ec8aa` on branch `py-3.11` (which already dropped Python `3.9`/`3.10`, added `3.14`/`3.15`, removed the `synthtool` header, deduplicated the `docs` session to `-r docs/requirements-docs.txt`, removed `setuptools` from dependency lists, dropped `--universal` from `release-procedure.md`, and removed Python 2 `object`/`super`/`mock`/`six.moves` shims). Package versioning (`NG2`) and [`.circleci/config.yml`](../../.circleci/config.yml) (`NG1`) are intentionally untouched.

### Target Files to Create, Modify, or Delete

#### 1. [`./README.md`](./README.md) (`docs/designs/README.md` — Create)

*   **Type / Scope:** Repository Maintainer Documentation (Index)
*   **Rationale & Proposed Changes:** Establish the `docs/designs/` directory contract stating that files here are **living** documents updated periodically via `/egm-drift` (not frozen ADRs), specify required header metadata (`Author`, `Status`, `Date`, `Document Type`, `Baseline Commit`), and add an index table linking to [`./python_version_policy.md`](./python_version_policy.md). Gives GitHub an automatic landing page without creating a duplicate `SITEMAP.md`.

#### 2. [`./python_version_policy.md`](./python_version_policy.md) (`docs/designs/python_version_policy.md` — Create)

*   **Type / Scope:** Repository Maintainer Documentation (Living Policy & Runbook)
*   **Rationale & Proposed Changes:** Commit this finalized design document as the single living policy, architecture record, canonical file inventory, and step-by-step maintainer checklist (saved at finalization of drafting). Kept outside `docs/source/` and `MANIFEST.in` so Sphinx `-W` builds and PyPI sdists are unaffected.

#### 3. [`../../CONTRIBUTING.md`](../../CONTRIBUTING.md) (Modify)

*   **Type / Scope:** Root Contributor Entry Point
*   **Rationale & Proposed Changes:** Upgrade the Read the Docs URL on line 4 from `http://` to `https://`. Append a `## Maintainer Documentation` section with relative GitHub links to [`./release-procedure.md`](../../release-procedure.md), [`./docs/designs/python_version_policy.md`](./python_version_policy.md), and [`./docs/designs/README.md`](./README.md) so internal maintainer docs are no longer orphaned.

#### 4. [`../../release-procedure.md`](../../release-procedure.md) (Modify)

*   **Type / Scope:** Root Maintainer Runbook
*   **Rationale & Proposed Changes:** Add a brief pointer to [`./docs/designs/python_version_policy.md`](./python_version_policy.md) for periodic `pip-audit` checks before release. Replace the broken rST-formatted link on line 30 with standard Markdown syntax (`[pydata-google-auth-feedstock](https://github.com/conda-forge/pydata-google-auth-feedstock/)`), and note that `requests` is explicit and any future PEP 508 `python_version` markers affect `noarch: python` recipes.

#### 5. [`../source/install.rst`](../source/install.rst) (Modify)

*   **Type / Scope:** User-Facing Sphinx Documentation
*   **Rationale & Proposed Changes:** Add a 2–3 sentence `Supported Python Versions` section (`-` underline matching existing H2s) stating that `pydata-google-auth` follows the Google Cloud Supported Python Versions policy (linking to `https://docs.cloud.google.com/python/docs/supported-python-versions` and directing users to PyPI metadata for exact currently supported versions, with no hardcoded table). Under `Dependencies` (lines 35–41), add `requests` and `oauthlib` alongside `google-auth` and `google-auth-oauthlib` so public docs reflect all four direct dependencies.

#### 6. [`../source/contributing.rst`](../source/contributing.rst) (Modify)

*   **Type / Scope:** Contributor Sphinx Documentation
*   **Rationale & Proposed Changes:** Append a short `Maintainer documentation` section (`=` underline matching existing H2s) after line 464 linking via **full HTTPS GitHub `main` URLs** (`https://github.com/pydata/pydata-google-auth/blob/main/...`) to `release-procedure.md`, `docs/designs/python_version_policy.md`, and `docs/designs/README.md` so links resolve on Read the Docs without 404s. Leave unrelated legacy text (`master`, commit prefixes) for a separate PR (`NG11`).

#### 7. [`../source/changelog.rst`](../source/changelog.rst) (Modify)

*   **Type / Scope:** Release Changelog (Sphinx)
*   **Rationale & Proposed Changes:** Add an unreleased entry documenting (as feature updates, **not** `**Breaking Change:**`): dropping Python `3.9`/`3.10`, adding Python `3.14`/`3.15`, declaring `google-auth[requests]`, `requests`, and `oauthlib` explicitly, dropping the `<3.0dev` upper bound on `google-auth`, and bumping minimum dependency versions per the `2026-12-02` `pip-audit` pass (including the five temporary transitive CVE overrides). Backfill the missing `1.9.1 / (2025-01-23)` heading for commit `28f012c` (`` :issue:`79` ``) so changelog history matches git tags.

#### 8. [`../source/conf.py`](../source/conf.py) (Modify)

*   **Type / Scope:** Sphinx Configuration
*   **Rationale & Proposed Changes:** Remove the obsolete Python 2 `# -*- coding: utf-8 -*-` encoding header on line 1 (dead-code cleanup per `G6`).

#### 9. [`../requirements-docs.txt`](../requirements-docs.txt) (Modify)

*   **Type / Scope:** Docs Build Dependencies
*   **Rationale & Proposed Changes:** Remove unused, archived `recommonmark` on line 12 (`conf.py` configures `source_suffix = ".rst"` only). Keep `sphinx==4.5.0` and `sphinxcontrib-*` upgrades deferred (`NG11`).

#### 10. [`../../setup.py`](../../setup.py) (Modify)

*   **Type / Scope:** Packaging Metadata
*   **Rationale & Proposed Changes:**
    *   Remove obsolete `# -*- coding: utf-8 -*-` (line 2) and deprecated `test_suite="tests"` (line 47).
    *   Update `readme()` (lines 10–12) to open `README.rst` relative to `__file__` with explicit `encoding="utf-8"`.
    *   Place a standalone comment block above `INSTALL_REQUIRES` reminding maintainers to: (1) avoid upper bounds wherever feasible, (2) keep `testing/constraints-<min>.txt` in sync (using standalone `#` comments above pins and omitting extras), (3) add pinned entries to the matching `testing/constraints-<ver>.txt` for any future PEP 508 `python_version` marker branch, (4) note that `python_version` markers affect `conda-forge` `noarch: python` recipes, and (5) migrate `nox -s lint` from `lower-bound-checker` to a marker-aware `packaging` helper if a `python_version` marker or `!=` exclusion is added.
    *   Populate `INSTALL_REQUIRES` with lowercase hyphenated canonical names in two clearly commented groups (no upper bounds):
        *   `# Direct dependencies`: `google-auth[requests] >= 2.49.1` (`<3.0dev` removed), `google-auth-oauthlib >= 0.4.6`, `requests >= 2.33.0`, `oauthlib >= 4.0.1`.
        *   `# Transitive CVE overrides`: `certifi >= 2026.10.18`, `cryptography >= 50.0.0`, `idna >= 3.15`, `pyasn1 >= 0.6.5`, `urllib3 >= 2.8.0` — each preceded by a comment stating the CVE/GHSA IDs, parent direct dependency, and removal trigger (per the `2026-12-02` table in [Technical Plan §2](#initial-audit-baseline-snapshot-frozen-2026-12-02--candidate-b)).

#### 11. [`../../.flake8`](../../.flake8) (Modify)

*   **Type / Scope:** Linter Configuration
*   **Rationale & Proposed Changes:** Add `E731` (previously defined under `[flake8]` in `setup.cfg`) to the `ignore` list on line 2 so existing flake8 rules stay identical after deleting `setup.cfg`.

#### 12. [`../../setup.cfg`](../../setup.cfg) (Delete)

*   **Type / Scope:** Legacy Tool Configuration
*   **Rationale & Proposed Changes:** Delete once unused `[isort]` (lines 17–20) is removed and `[flake8] ignore = E731` (lines 14–15) is consolidated into `.flake8` (assuming the separate prerequisite PR removed version-tool config). Confirmed zero references across the repository.

#### 13. [`../../.stickler.yml`](../../.stickler.yml) (Delete)

*   **Type / Scope:** Dead CI Configuration
*   **Rationale & Proposed Changes:** Delete defunct Stickler CI config referencing nonexistent `./pyproject.toml`.

#### 14. [`../../requirements.txt`](../../requirements.txt) (Delete)

*   **Type / Scope:** Dead Unpinned Requirement File
*   **Rationale & Proposed Changes:** Delete unpinned, unreferenced duplicate dependency list (`google-auth`, `google-auth-oauthlib`); `setup.py` is the single source of truth.

#### 15. [`../../requirements-dev.txt`](../../requirements-dev.txt) (Delete)

*   **Type / Scope:** Dead Unpinned Dev Requirement File
*   **Rationale & Proposed Changes:** Delete incomplete, unpinned, unreferenced dev dependency list; `noxfile.py` declares session tools explicitly.

#### 16. [`../../ci/requirements-conda.txt`](../../ci/requirements-conda.txt) (Delete)

*   **Type / Scope:** Dead Unpinned Conda Requirement File
*   **Rationale & Proposed Changes:** Delete unpinned, unreferenced duplicate conda dependency list (also deletes the empty `ci/` directory). External `conda-forge/pydata-google-auth-feedstock` owns the conda recipe.

#### 17. [`../../noxfile.py`](../../noxfile.py) (Modify)

*   **Type / Scope:** Local Test & Lint Automation
*   **Rationale & Proposed Changes:**
    *   Remove obsolete `# -*- coding: utf-8 -*-` header (line 1).
    *   Remove dead `synthtool` leftovers: `# 'docfx'` comment (line 33), nonexistent `--cov-config=.coveragerc` flags in `default()` (line 105) and `system()` (line 164), dead `tests/system.py` path check (line 125; keep `tests/system/` folder check), unused `GOOGLE_API_USE_CLIENT_CERTIFICATE` / `pyopenssl` block (lines 131–133), unused `session.install("--pre", "grpcio")` (lines 141–142), and unused `"google-cloud-testutils"` in `system()` (line 150).
    *   In `lint(session)` (lines 48–61): drop redundant `--append-config .flake8` (auto-loaded from `.flake8` once `setup.cfg` is deleted); add `"google-cloud-testutils"` to `session.install(...)`; install package metadata without runtime deps (`session.install("--no-deps", "-e", ".")`); compute `min_python` numerically by splitting version parts to integer tuples from `UNIT_TEST_PYTHON_VERSIONS` (never lexicographic string sort); assert `min_python` matches `DEFAULT_PYTHON_VERSION` (optional sanity guard); and run `lower-bound-checker check --package-name pydata-google-auth --constraints-file <testing/constraints-{min_python}.txt>`.
    *   In `default(session)` (after line 95): run `python -m pip list` and `python -m pip check` so test output records every installed package version and catches broken metadata.

#### 18. [`../../testing/constraints-3.11.txt`](../../testing/constraints-3.11.txt) (Modify)

*   **Type / Scope:** Minimum-Version Test Constraints
*   **Rationale & Proposed Changes:** Rewrite header as standalone `#` lines documenting the verified `lower-bound-checker 1.7.1` rules (standalone `#` comments *above* pins only—no inline trailing `#` comments; omit `[requests]` extras; never run `lower-bound-checker update`; use canonical lowercase hyphenated names; manually delete stale pins when pruning CVE overrides because `.issuperset()` ignores extra entries; add pins to matching `testing/constraints-<ver>.txt` for any future `python_version` marker branch; update `conda-forge` note). Pin exact Candidate B lower bounds using two standalone comment headers:
    *   `# Direct dependencies`: `google-auth==2.49.1`, `google-auth-oauthlib==0.4.6`, `requests==2.33.0`, `oauthlib==4.0.1`.
    *   `# Transitive CVE overrides` (each preceded by a standalone `#` rationale/removal-trigger line): `certifi==2026.10.18`, `cryptography==50.0.0`, `idna==3.15`, `pyasn1==0.6.5`, `urllib3==2.8.0`.

#### 19. [`../../testing/constraints-3.12.txt`](../../testing/constraints-3.12.txt), [`3.13`](../../testing/constraints-3.13.txt), [`3.14`](../../testing/constraints-3.14.txt), [`3.15`](../../testing/constraints-3.15.txt) (Retain / Optional Comment)

*   **Type / Scope:** Per-Version Placeholder Constraint Files
*   **Rationale & Proposed Changes:** Retain all four files in `testing/` (`NG8`). Optionally add a single standalone `#` comment line in each explaining the file is intentionally empty so `nox` installs latest compatible versions unless a `python_version` marker branch or temporary pin applies.

#### 20. [`../../pydata_google_auth/cache.py`](../../pydata_google_auth/cache.py) (Modify)

*   **Type / Scope:** Core Package Module
*   **Rationale & Proposed Changes:** Add explicit top-level imports for `google.auth.exceptions` and `google.auth.transport.requests` (currently used implicitly at lines 54, 57, 258, and 261 via `__init__.py` import order). Replace legacy `IOError` aliases with `OSError` at lines 85, 236, and 244.

#### 21. [`../../pydata_google_auth/auth.py`](../../pydata_google_auth/auth.py) (Modify)

*   **Type / Scope:** Core Package Module
*   **Rationale & Proposed Changes:** Replace legacy `IOError` alias with `OSError` at line 232. Keep `auth_local_webserver` unchanged (`NG11`).

#### 22. [`../../pydata_google_auth/_webserver.py`](../../pydata_google_auth/_webserver.py) (Modify)

*   **Type / Scope:** Internal Package Module
*   **Rationale & Proposed Changes:** Replace legacy `socket.error` alias with `OSError` at line 32.

#### 23. [`../../tests/unit/test_auth.py`](../../tests/unit/test_auth.py) (Modify)

*   **Type / Scope:** Unit Tests
*   **Rationale & Proposed Changes:** Remove obsolete `# -*- coding: utf-8 -*-` header (line 1).

#### 24. [`../../tests/unit/test_webserver.py`](../../tests/unit/test_webserver.py) (Modify)

*   **Type / Scope:** Unit Tests
*   **Rationale & Proposed Changes:** Remove obsolete `# -*- coding: utf-8 -*-` header (line 1). Replace `socket.error` with `OSError` at lines 33 and 45.

#### 25. [`../../tests/unit/test_cache.py`](../../tests/unit/test_cache.py) (Modify)

*   **Type / Scope:** Unit Tests
*   **Rationale & Proposed Changes:** Add a focused test (e.g., subprocess or isolated module check) verifying `pydata_google_auth.cache` imports `google.auth.exceptions` and `google.auth.transport.requests` explicitly without relying on prior import of `pydata_google_auth.auth`.

*(Count note: item 19 groups the four retained sibling placeholder files `testing/constraints-3.{12..15}.txt`, yielding 25 numbered entries covering 28 file paths total.)*

### Verification Plan

Because CircleCI uses deprecated `thekevjames/nox` (`NG1`), run all verification commands locally before merging:

*   **Static Analysis, Formatting, and Lower-Bound Parity:**
    *   Run `nox -s lint` and confirm `black --check`, `flake8`, and `lower-bound-checker check --package-name pydata-google-auth --constraints-file testing/constraints-3.11.txt` all exit `0`.
    *   *Negative parity spot-check (one-time during rollout):* Temporarily change one floor in `setup.py` (or comment out one pin in `testing/constraints-3.11.txt`), verify `nox -s lint` exits non-zero reporting the mismatch, and revert.
*   **Unit Tests and Coverage:**
    *   Run `nox -s unit-3.11 cover`. Confirm: (a) logged `pip list` matches every Candidate B exact pin in `testing/constraints-3.11.txt`, (b) `python -m pip check` exits `0`, (c) all unit tests pass (including the new `cache` standalone-import check) with no `.coveragerc` errors/warnings, and (d) `coverage report --fail-under=60` exits `0`.
    *   Run `nox -s unit-3.12`, `nox -s unit-3.13`, `nox -s unit-3.14`, and `nox -s unit-3.15` locally and confirm all pass (use `--no-error-on-missing-interpreters` only for partial checks; run all five before merge).
*   **Build Artifacts and `setuptools`-Free / `six`-Free Smoke Test:**
    *   Build sdist and wheel (`uvx --from build pyproject-build` or `python -m build`), then run `uvx twine check dist/*`.
    *   Inspect the built wheel's `METADATA` to confirm `Requires-Python: >=3.11`, classifiers `3.11`–`3.15`, all 9 `Requires-Dist` entries (including `google-auth[requests]>=2.49.1` without `<3.0dev`), and no `setuptools` dependency.
    *   Install the built wheel with `-c testing/constraints-3.11.txt` into a fresh Python `3.11` venv created without `pip`/`setuptools`, confirm `setuptools` and `six` are absent, and run an import + `InstalledAppFlow.from_client_config(...).authorization_url()` + `google.auth.transport.requests.Request()` smoke check.
*   **Periodic Vulnerability Audit (`uv` + `pip-audit`):**
    *   Run `uv pip compile --resolution=lowest --no-build --python-version 3.11 setup.py -o <tmp>/lowest-3.11.txt` and `uv pip compile --resolution=lowest --no-build --python-version 3.15 setup.py -o <tmp>/lowest-3.15.txt`.
    *   Run `uvx pip-audit -r <tmp>/lowest-3.11.txt --no-deps --disable-pip` (and same for `lowest-3.15.txt`) and confirm `No known vulnerabilities found` (exit `0`).
*   **Documentation Build:**
    *   Run `nox -s docs` (`sphinx-build -W`) and confirm exit `0` with zero warnings after removing `recommonmark` and editing `install.rst`, `contributing.rst`, `changelog.rst`, and `conf.py`.
    *   Spot-check relative paths in `.md` files and full GitHub HTTPS URLs in `.rst` files.
*   **System Tests:**
    *   Interactive browser OAuth credentials are required for `tests/system/test_auth.py`; set `RUN_SYSTEM_TESTS=false` when no OAuth flow behavior changed.
*   **Post-Release Follow-Up (Asynchronous):**
    *   When cutting the next feature release (`1.10.0`), follow `release-procedure.md`, keep `1.9.1` un-yanked on PyPI, and update `conda-forge/pydata-google-auth-feedstock` afterward.

--------------------------------------------------------------------------------

<!-- Provenance: Indicates initial structural drafting via EGM. -->

*Drafted with EGM*


