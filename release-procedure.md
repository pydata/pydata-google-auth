# Releasing pydata-google-auth

*   Run the periodic `uv` + `pip-audit` minimum-dependency check documented in [Python version support policy](./docs/designs/python_version_policy.md) before cutting a release.

*   Update `__version__` in `pydata_google_auth/version.py` and update the CHANGELOG. Example: https://github.com/pydata/pydata-google-auth/pull/60

*   Tag commit

        git tag -a x.x.x -m 'Version x.x.x'

*   and push to github

        git push upstream main --tags

*   Build the package

        git clean -xfd
        python setup.py sdist bdist_wheel

*   Upload to test PyPI

        twine upload --repository testpypi dist/*

*   Try out test PyPI package

        pip install --upgrade --index-url https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple pydata-google-auth

*   Upload to PyPI

        twine upload dist/*

*   Do a pull-request to the feedstock on [pydata-google-auth-feedstock](https://github.com/conda-forge/pydata-google-auth-feedstock/)

        update the version
        update the SHA256 (retrieve from PyPI)
        update Python version bounds and dependencies if changed
        mirror explicit requests, oauthlib, and all active transitive CVE overrides from setup.py (note any future python_version markers affect noarch: python recipes)
