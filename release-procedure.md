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
