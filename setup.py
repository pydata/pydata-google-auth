#!/usr/bin/env python

import os
from setuptools import find_packages, setup

NAME = "pydata-google-auth"

package_root = os.path.abspath(os.path.dirname(__file__))

version = {}
with open(
    os.path.join(package_root, "pydata_google_auth", "version.py"), encoding="utf-8"
) as fp:
    exec(fp.read(), version)
version = version["__version__"]


def readme():
    with open(os.path.join(package_root, "README.rst"), encoding="utf-8") as f:
        return f.read()


# Policy: docs/designs/python_version_policy.md (avoid upper bounds except for
# verified incompatibilities; mirror lower bounds in testing/constraints-<min>.txt).
INSTALL_REQUIRES = [
    # Direct dependencies
    "google-auth[requests] >= 2.49.1",
    "google-auth-oauthlib >= 1.0.0",
    "oauthlib >= 4.0.1",
    # Transitive CVE overrides (long-lived; re-check during periodic pip-audit runs)
    # Parent: google-auth[requests]
    # Advisories: PYSEC-2023-74, PYSEC-2026-1872, PYSEC-2026-1873, PYSEC-2026-2275
    # Removal trigger: drop once google-auth[requests] requires >=2.33.0
    "requests >= 2.33.0",
    # Parent: requests
    # Advisories: PYSEC-2023-135, PYSEC-2024-230, PYSEC-2026-4320
    # Removal trigger: drop once requests requires >=2026.10.18
    "certifi >= 2026.10.18",
    # Parent: google-auth
    # Advisories: PYSEC-2026-3552 and 16 earlier advisories on 38.0.3-49.0.0
    # Removal trigger: drop once google-auth requires >=50.0.0
    "cryptography >= 50.0.0",
    # Parent: requests
    # Advisories: PYSEC-2024-60, PYSEC-2026-215
    # Removal trigger: drop once requests requires >=3.15
    "idna >= 3.15",
    # Parent: google-auth (via pyasn1-modules)
    # Advisories: PYSEC-2026-2263, PYSEC-2026-3455..3457, CVE-2026-119194..119197
    # Removal trigger: drop once pyasn1-modules or google-auth requires >=0.6.5
    "pyasn1 >= 0.6.5",
    # Parent: requests
    # Advisories: PYSEC-2026-4177 and 10 earlier advisories
    # Removal trigger: drop once requests requires >=2.8.0
    "urllib3 >= 2.8.0",
]

setup(
    name=NAME,
    version=version,
    description="PyData helpers for authenticating to Google APIs",
    long_description=readme(),
    license="BSD License",
    author="The PyData Development Team",
    author_email="pydata@googlegroups.com",
    url="https://github.com/pydata/pydata-google-auth",
    classifiers=[
        "Development Status :: 5 - Production/Stable",
        "Environment :: Console",
        "Intended Audience :: Science/Research",
        "Operating System :: OS Independent",
        "Programming Language :: Python",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Programming Language :: Python :: 3.13",
        "Programming Language :: Python :: 3.14",
        "Programming Language :: Python :: 3.15",
        "Topic :: Scientific/Engineering",
        "License :: OSI Approved :: BSD License",
    ],
    keywords="data",
    install_requires=INSTALL_REQUIRES,
    packages=find_packages(exclude=["contrib", "docs", "tests*"]),
    python_requires=">=3.11",
)
