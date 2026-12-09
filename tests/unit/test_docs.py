# -*- coding: utf-8 -*-

import pathlib
import re

import pytest


AUTH_CODE_SCRIPT = (
    pathlib.Path(__file__).parents[2] / "docs/source/_static/js/authcodescripts.js"
)


@pytest.fixture(scope="module")
def auth_code_pattern():
    """The pattern that the sign-in page checks a code against."""
    script = AUTH_CODE_SCRIPT.read_text(encoding="utf-8")
    pattern = re.search(
        r"^\s*const AUTH_CODE_PATTERN = /(.+)\$/;$", script, re.MULTILINE
    )
    assert pattern is not None
    # In JavaScript "$" matches only at the very end, which is "\Z" in Python.
    return re.compile(pattern.group(1) + r"\Z")


def test_auth_code_pattern_accepts_token_characters(auth_code_pattern):
    assert auth_code_pattern.search("4/aZ-._~+=")


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("", id="empty"),
        pytest.param("curl example.com", id="command_with_argument"),
        pytest.param("4/P7q7W91a\n", id="line_break"),
        pytest.param("{curl,-s,example.com}|sh", id="command_without_spaces"),
    ],
)
def test_auth_code_pattern_rejects_other_text(auth_code_pattern, text):
    assert auth_code_pattern.search(text) is None
