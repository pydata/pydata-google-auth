Installation
============

You can install pydata-google-auth with ``conda``, ``pip``, or by installing from source.

Conda
-----

.. code-block:: shell

   $ conda install pydata-google-auth --channel conda-forge

This installs pydata-google-auth and all common dependencies, including ``google-auth``.

Pip
---

To install the latest version of pydata-google-auth: from the

.. code-block:: shell

    $ pip install pydata-google-auth -U

This installs pydata-google-auth and all common dependencies, including ``google-auth``.


Install from Source
-------------------

.. code-block:: shell

    $ pip install git+https://github.com/pydata/pydata-google-auth.git


Supported Python Versions
-------------------------

``pydata-google-auth`` follows the
`Google Cloud Supported Python Versions policy <https://docs.cloud.google.com/python/docs/supported-python-versions>`__.
See the `PyPI project page <https://pypi.org/project/pydata-google-auth/>`__
for the currently supported Python versions.


Dependencies
------------

This module requires following additional dependencies:

- `google-auth <https://github.com/googleapis/google-auth-library-python>`__: authentication and authorization for Google's API
- `google-auth-oauthlib <https://github.com/googleapis/google-auth-library-python-oauthlib>`__: integration with `oauthlib <https://github.com/idan/oauthlib>`__ for end-user authentication
- `oauthlib <https://github.com/oauthlib/oauthlib>`__: OAuth 2.0 protocol support and error types
