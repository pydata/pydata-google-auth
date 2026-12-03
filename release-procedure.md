# Releasing pydata-google-auth

*   Run the periodic `uv` + `pip-audit` minimum-dependency check documented in [Python version support policy](./docs/designs/python_version_policy.md) before cutting a release.

*   Update `version` in `pyproject.toml`, update `__version__` in `pydata_google_auth/version.py` (`nox -s lint` checks that both match), and update the CHANGELOG. Example: https://github.com/pydata/pydata-google-auth/pull/60

*   Run lint and packaging verification, and confirm the working tree is clean (`git status --porcelain` outputs nothing)

        nox -s lint
        nox -s lint_packaging
        git status --porcelain

*   Build and strictly validate the package (requires PyPI package `build`, e.g. `pip install "build>=1.2.0" "twine>=6.1.0"`, or run `uvx --from build pyproject-build` in place of `python -m build`)

        rm -rf dist build *.egg-info
        python -m build
        twine check --strict dist/*

*   Upload to test PyPI

        twine upload --repository testpypi dist/*

*   Try out test PyPI package in an isolated venv (install runtime dependencies from PyPI first, then install `pydata-google-auth` from TestPyPI with `--no-deps` to avoid `--extra-index-url` dependency confusion)

        python -m venv /tmp/testpypi-venv
        /tmp/testpypi-venv/bin/pip install --index-url https://pypi.org/simple .
        /tmp/testpypi-venv/bin/pip uninstall -y pydata-google-auth
        /tmp/testpypi-venv/bin/pip install --no-deps --index-url https://test.pypi.org/simple/ pydata-google-auth==x.x.x
        /tmp/testpypi-venv/bin/python -P -c "import pydata_google_auth; print(pydata_google_auth.__version__)"
        rm -rf /tmp/testpypi-venv

*   Tag commit and push to github (only after build, `twine check --strict`, and TestPyPI verification succeed)

        git tag -a x.x.x -m 'Version x.x.x'
        git push upstream main x.x.x

*   Upload to PyPI

        twine upload dist/*
