To build a local copy of the ``pydata-google-auth`` documentation from the
repository root, install ``nox`` and run (with Python 3.11 available):

.. code-block:: shell

    git clone git@github.com:pydata/pydata-google-auth.git
    cd pydata-google-auth
    nox -s docs

The generated HTML output is written to ``docs/source/_build/html/index.html``.
