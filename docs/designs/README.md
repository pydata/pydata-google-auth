# Design Documents

Living architecture, policy, and modernization designs for `pydata-google-auth`. These files live outside `docs/source/` so Sphinx documentation builds and PyPI source distributions exclude them.

| Document | Status | Date | Author | Scope |
| :--- | :--- | :--- | :--- | :--- |
| [`python_version_policy.md`](./python_version_policy.md) | Active | 2026-12-03 | Tim Swena | Google Cloud Python version support policy, minimum dependency floors, CVE audit runbook, and `lower-bound-checker` setup |
| [`tooling_modernization.md`](./tooling_modernization.md) | Approved | 2026-12-03 | Tim Swena | PEP 621/639 packaging, `ruff` and `pre-commit`, single official PyPI distribution channel, Sphinx `9.2.0` on Python `3.14`, and GitHub Pages mirror |

## Conventions

*   **Living documents:** Update active designs in the same PR when repository behavior changes, and reconcile drift with the `/egm-drift` skill ([Elephant-Goldfish Model](https://github.com/google/elephant-goldfish-model)).
*   **Statuses:** Use `Draft`, `Approved`, `Active`, or `Superseded`. Every design except `Superseded` designs is maintained as a living document.
*   **Superseded designs:** Stop syncing once replaced, set status to `Superseded`, and link directly to the replacement design document in both the document header and the table above.
*   **Links:** Use relative Markdown links in `.md` files (`./`, `../`, `../../`) and absolute `https://github.com/pydata/pydata-google-auth/blob/main/...` anonymous links (`__`) when referencing these files from Sphinx `.rst` docs.
