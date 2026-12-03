# Copyright 2018 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import os
import pathlib
import shutil

import nox


BLACK_VERSION = "black==22.12.0"
BLACK_PATHS = ["docs", "pydata_google_auth", "tests", "noxfile.py", "setup.py"]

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

CURRENT_DIRECTORY = pathlib.Path(__file__).parent.absolute()

nox.options.sessions = [
    "unit",
    "cover",
    "lint",
    "lint_setup_py",
    "docs",
]

# Error if a python version is missing
nox.options.error_on_missing_interpreters = True


@nox.session(python=DEFAULT_PYTHON_VERSION)
def lint(session):
    """Run linters.

    Returns a failure if the linters find linting errors or sufficiently
    serious code quality issues.
    """
    session.install("flake8", BLACK_VERSION, "google-cloud-testutils>=1.7.1")
    session.install("--no-deps", "-e", ".")
    session.run(
        "black",
        "--check",
        *BLACK_PATHS,
    )
    session.run("flake8", "pydata_google_auth", "tests")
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


@nox.session(python=DEFAULT_PYTHON_VERSION)
def blacken(session):
    """Run black. Format code to uniform standard."""
    session.install(BLACK_VERSION)
    session.run(
        "black",
        *BLACK_PATHS,
    )


@nox.session(python=DEFAULT_PYTHON_VERSION)
def lint_setup_py(session):
    """Verify that setup.py is valid (including RST check)."""
    session.install("docutils", "pygments")
    session.run("python", "setup.py", "check", "--restructuredtext", "--strict")


def default(session):
    # Install all test dependencies, then install this package in-place.

    constraints_path = str(
        CURRENT_DIRECTORY / "testing" / f"constraints-{session.python}.txt"
    )
    session.install(
        "pyfakefs",
        "pytest",
        "pytest-cov",
        "-c",
        constraints_path,
    )

    session.install("-e", ".", "-c", constraints_path)
    session.run("python", "-m", "pip", "list")
    session.run("python", "-m", "pip", "check")

    # Run py.test against the unit tests.
    session.run(
        "py.test",
        "--quiet",
        f"--junitxml=unit_{session.python}_sponge_log.xml",
        "--cov=pydata_google_auth",
        "--cov=tests/unit",
        "--cov-append",
        "--cov-report=",
        "--cov-fail-under=0",
        os.path.join("tests", "unit"),
        *session.posargs,
    )


@nox.session(python=UNIT_TEST_PYTHON_VERSIONS)
def unit(session):
    """Run the unit test suite."""
    default(session)


@nox.session(python=SYSTEM_TEST_PYTHON_VERSIONS)
def system(session):
    """Run the system test suite."""
    constraints_path = str(
        CURRENT_DIRECTORY / "testing" / f"constraints-{session.python}.txt"
    )
    system_test_folder_path = os.path.join("tests", "system")

    # Check the value of `RUN_SYSTEM_TESTS` env var. It defaults to true.
    if os.environ.get("RUN_SYSTEM_TESTS", "true") == "false":
        session.skip("RUN_SYSTEM_TESTS is set to false, skipping")

    system_test_folder_exists = os.path.exists(system_test_folder_path)
    # Sanity check: only run tests if found.
    if not system_test_folder_exists:
        session.skip("System tests were not found")

    # Install all test dependencies, then install this package into the
    # virtualenv's dist-packages.
    session.install(
        "pytest",
        "pytest-cov",
        "-c",
        constraints_path,
    )
    session.install("-e", ".", "-c", constraints_path)
    session.run("python", "-m", "pip", "list")
    session.run("python", "-m", "pip", "check")

    # Run py.test against the system tests.
    session.run(
        "py.test",
        "--quiet",
        f"--junitxml=system_{session.python}_sponge_log.xml",
        "--cov=pydata_google_auth",
        "--cov=tests/system",
        "--cov-append",
        "--cov-report=",
        "--cov-fail-under=0",
        system_test_folder_path,
        *session.posargs,
    )


@nox.session(python=DEFAULT_PYTHON_VERSION)
def cover(session):
    """Run the final coverage report.

    This outputs the coverage report aggregating coverage from the unit
    test runs (not system test runs), and then erases coverage data.
    """
    session.install("coverage", "pytest-cov")
    session.run("coverage", "report", "--show-missing", "--fail-under=60")

    session.run("coverage", "erase")


@nox.session(python=DEFAULT_PYTHON_VERSION)
def docs(session):
    """Build the docs for this library."""

    session.install("-e", ".")
    session.install("-r", os.path.join("docs", "requirements-docs.txt"))

    shutil.rmtree(os.path.join("docs", "source", "_build"), ignore_errors=True)
    session.run(
        "sphinx-build",
        "-W",  # warnings as errors
        "-T",  # show full traceback on exception
        "-N",  # no colors
        "-b",
        "html",
        "-d",
        os.path.join("docs", "source", "_build", "doctrees", ""),
        os.path.join("docs", "source", ""),
        os.path.join("docs", "source", "_build", "html", ""),
    )
