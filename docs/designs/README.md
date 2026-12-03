# Design Documents

Architecture, policy, and modernization design records for `pydata-google-auth`. These files live outside `docs/source/` so Sphinx documentation builds and PyPI source distributions exclude them.

| Document | Status | Date | Author | Scope |
| :--- | :--- | :--- | :--- | :--- |
| [`python_version_policy.md`](./python_version_policy.md) | Active — Living Policy | 2026-12-03 | Tim Swena | Google Cloud Python version support policy, minimum dependency floors, CVE audit runbook, and `lower-bound-checker` setup |
| [`tooling_modernization.md`](./tooling_modernization.md) | Approved | 2026-12-03 | Tim Swena | PEP 621/639 packaging, `ruff` and `pre-commit`, single official PyPI distribution channel, Sphinx `9.2.0` on Python `3.14`, and GitHub Pages mirror |

## Conventions

*   Add every new document under `docs/designs/` to the table above (keep status updated as `Draft`, `Approved`, `Implemented`, or `Active — Living Policy`).
*   Use relative Markdown links in `.md` files (`./`, `../`, `../../`) and absolute `https://github.com/pydata/pydata-google-auth/blob/main/...` anonymous links (`__`) when referencing these files from Sphinx `.rst` docs.
