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
import tarfile
import zipfile

import nox

nox.needs_version = ">=2024.3.2"
nox.options.default_venv_backend = "uv|virtualenv"

BLACK_VERSION = "black==22.12.0"
BLACK_PATHS = ["docs", "pydata_google_auth", "tests", "noxfile.py"]

_VERSION_PARITY_SCRIPT = """\
import ast
import pathlib
import sys
import tomllib

pyproject_path = pathlib.Path(sys.argv[1])
version_path = pathlib.Path(sys.argv[2])
pyproject_version = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))[
    "project"
]["version"]
tree = ast.parse(version_path.read_text(encoding="utf-8"))
module_version = None
for node in tree.body:
    if isinstance(node, ast.Assign):
        for target in node.targets:
            if isinstance(target, ast.Name) and target.id == "__version__":
                module_version = ast.literal_eval(node.value)
if pyproject_version != module_version:
    sys.exit(
        f"Version mismatch: {pyproject_path.name} has {pyproject_version!r}, "
        f"{version_path} has {module_version!r}"
    )
"""

_FORBIDDEN_ARCHIVE_DIRS = frozenset({"docs", "tests", "testing", "__pycache__"})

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
    "lint_packaging",
    "docs",
]

# Error if a python version is missing
nox.options.error_on_missing_interpreters = True


def _log_and_check_env(session):
    """Log installed packages and validate dependency integrity."""
    if session.venv_backend == "uv":
        venv_location = str(session.virtualenv.location)
        session.run("uv", "pip", "list", "--python", venv_location, external=True)
        session.run("uv", "pip", "check", "--python", venv_location, external=True)
    else:
        session.run("python", "-m", "pip", "list")
        session.run("python", "-m", "pip", "check")


def _assert_no_forbidden_members(session, archive_name, member_paths):
    for member in member_paths:
        parts = member.split("/")
        if member.endswith(".pyc") or any(
            part in _FORBIDDEN_ARCHIVE_DIRS for part in parts
        ):
            session.error(f"Forbidden entry in {archive_name}: {member}")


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
    session.run(
        "python",
        "-c",
        _VERSION_PARITY_SCRIPT,
        str(CURRENT_DIRECTORY / "pyproject.toml"),
        str(CURRENT_DIRECTORY / "pydata_google_auth" / "version.py"),
    )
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
def lint_packaging(session):
    """Build sdist and wheel in a temp directory and verify metadata and contents."""
    session.install("build>=1.2.0", "twine>=6.1.0")
    build_dir = pathlib.Path(session.create_tmp()) / "dist"
    shutil.rmtree(build_dir, ignore_errors=True)
    build_dir.mkdir(parents=True)

    build_cmd = ["python", "-m", "build", "--outdir", str(build_dir)]
    if session.venv_backend == "uv":
        build_cmd.extend(["--installer", "uv"])
    session.run(*build_cmd)

    sdists = sorted(build_dir.glob("*.tar.gz"))
    wheels = sorted(build_dir.glob("*.whl"))
    if len(sdists) != 1 or len(wheels) != 1:
        session.error(
            f"Expected 1 sdist and 1 wheel in {build_dir}, "
            f"found {len(sdists)} sdist(s) and {len(wheels)} wheel(s)"
        )

    sdist, wheel = sdists[0], wheels[0]
    session.run("twine", "check", "--strict", str(sdist), str(wheel))

    if not sdist.name.startswith("pydata_google_auth-"):
        session.error(f"Unexpected sdist filename: {sdist.name}")
    sdist_prefix = sdist.name[: -len(".tar.gz")]
    with tarfile.open(sdist, "r:gz") as tf:
        sdist_members = tf.getnames()
    sdist_set = set(sdist_members)
    for required in ("pyproject.toml", "README.rst", "LICENSE.txt"):
        expected = f"{sdist_prefix}/{required}"
        if expected not in sdist_set:
            session.error(f"Missing {expected} in {sdist.name}")
    if not any(
        m.startswith(f"{sdist_prefix}/pydata_google_auth/") and m.endswith(".py")
        for m in sdist_members
    ):
        session.error(f"Missing pydata_google_auth/*.py in {sdist.name}")
    sdist_rel_members = [
        m[len(sdist_prefix) + 1 :] if m.startswith(f"{sdist_prefix}/") else m
        for m in sdist_members
    ]
    _assert_no_forbidden_members(session, sdist.name, sdist_rel_members)

    with zipfile.ZipFile(wheel) as zf:
        wheel_members = zf.namelist()
    if not any(
        m.startswith("pydata_google_auth/") and m.endswith(".py") for m in wheel_members
    ):
        session.error(f"Missing pydata_google_auth/*.py in {wheel.name}")
    if not any(
        len(m.split("/")) == 3
        and m.split("/")[0].endswith(".dist-info")
        and m.endswith("/licenses/LICENSE.txt")
        for m in wheel_members
    ):
        session.error(f"Missing *.dist-info/licenses/LICENSE.txt in {wheel.name}")
    _assert_no_forbidden_members(session, wheel.name, wheel_members)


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
    _log_and_check_env(session)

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
    _log_and_check_env(session)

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

    session.install(
        "--require-hashes",
        "--no-deps",
        "--only-binary",
        ":all:",
        "-r",
        os.path.join("docs", "requirements-docs.lock"),
    )
    session.install("--no-build-isolation", "--no-deps", "--no-index", ".")
    _log_and_check_env(session)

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
