import argparse
import json
from unittest import mock

import pytest

from pydata_google_auth import __main__ as cli
from pydata_google_auth import auth
from pydata_google_auth import exceptions


@pytest.mark.parametrize("section_name", ["installed", "web"])
def test_load_client_secrets_reads_google_client_secrets_json(tmp_path, section_name):
    secrets_path = tmp_path / "client_secrets.json"
    secrets_path.write_text(
        json.dumps(
            {
                section_name: {
                    "client_id": "test-client-id.apps.googleusercontent.com",
                    "client_secret": "test-client-secret",
                    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                    "token_uri": "https://oauth2.googleapis.com/token",
                }
            }
        ),
        encoding="utf-8",
    )

    client_id, client_secret = cli.load_client_secrets(str(secrets_path))

    assert client_id == "test-client-id.apps.googleusercontent.com"
    assert client_secret == "test-client-secret"


def test_load_client_secrets_reads_utf8_bom_json(tmp_path):
    secrets_path = tmp_path / "client_secrets.json"
    payload = json.dumps(
        {
            "installed": {
                "client_id": "bom-client-id",
                "client_secret": "bom-client-secret",
            }
        }
    )
    secrets_path.write_bytes(b"\xef\xbb\xbf" + payload.encode("utf-8"))

    client_id, client_secret = cli.load_client_secrets(str(secrets_path))

    assert client_id == "bom-client-id"
    assert client_secret == "bom-client-secret"


def test_load_client_secrets_expands_user_home_directory(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    secrets_path = tmp_path / "client_secrets.json"
    secrets_path.write_text(
        json.dumps(
            {
                "installed": {
                    "client_id": "home-client-id",
                    "client_secret": "home-client-secret",
                }
            }
        ),
        encoding="utf-8",
    )

    client_id, client_secret = cli.load_client_secrets("~/client_secrets.json")

    assert client_id == "home-client-id"
    assert client_secret == "home-client-secret"


def test_load_client_secrets_raises_when_file_missing(tmp_path):
    missing_path = tmp_path / "does_not_exist.json"

    with pytest.raises(
        exceptions.PyDataCredentialsError, match="Could not read client secrets file"
    ):
        cli.load_client_secrets(str(missing_path))


def test_load_client_secrets_raises_when_file_exceeds_size_limit(monkeypatch, tmp_path):
    monkeypatch.setattr(cli, "_MAX_CLIENT_SECRETS_FILE_BYTES", 32)
    secrets_path = tmp_path / "oversized.json"
    secrets_path.write_text(
        json.dumps(
            {
                "installed": {
                    "client_id": "a" * 64,
                    "client_secret": "super-secret-value",
                }
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(
        exceptions.PyDataCredentialsError, match="exceeds maximum allowed size"
    ) as exc_info:
        cli.load_client_secrets(str(secrets_path))

    assert "super-secret-value" not in str(exc_info.value)


@pytest.mark.parametrize(
    "raw_bytes",
    [
        pytest.param(b"{not valid json super-secret-value", id="malformed_json"),
        pytest.param(b"\xff\xfeinvalid-utf8-super-secret-value", id="invalid_utf8"),
    ],
)
def test_load_client_secrets_raises_on_unparseable_file(tmp_path, raw_bytes):
    secrets_path = tmp_path / "invalid.json"
    secrets_path.write_bytes(raw_bytes)

    with pytest.raises(
        exceptions.PyDataCredentialsError, match="Could not parse client secrets file"
    ) as exc_info:
        cli.load_client_secrets(str(secrets_path))

    assert "super-secret-value" not in str(exc_info.value)
    assert exc_info.value.__cause__ is None
    assert exc_info.value.__context__ is None


@pytest.mark.parametrize(
    "payload",
    [
        pytest.param([], id="list"),
        pytest.param("plain-secret", id="string"),
        pytest.param(None, id="null"),
        pytest.param(123, id="number"),
    ],
)
def test_load_client_secrets_raises_when_top_level_not_object(tmp_path, payload):
    secrets_path = tmp_path / "non_object.json"
    secrets_path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(
        exceptions.PyDataCredentialsError,
        match="top-level JSON value must be an object",
    ):
        cli.load_client_secrets(str(secrets_path))


@pytest.mark.parametrize(
    "payload",
    [
        pytest.param({}, id="empty_object"),
        pytest.param(
            {"client_id": "flat-id", "client_secret": "flat-secret"},
            id="flat_credentials",
        ),
        pytest.param({"type": "service_account"}, id="service_account"),
    ],
)
def test_load_client_secrets_raises_when_missing_app_section(tmp_path, payload):
    secrets_path = tmp_path / "missing_section.json"
    secrets_path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(
        exceptions.PyDataCredentialsError,
        match="expected an 'installed' or 'web' configuration",
    ):
        cli.load_client_secrets(str(secrets_path))


def test_load_client_secrets_raises_when_both_installed_and_web_present(tmp_path):
    secrets_path = tmp_path / "ambiguous.json"
    secrets_path.write_text(
        json.dumps(
            {
                "installed": {"client_id": "id-1", "client_secret": "secret-1"},
                "web": {"client_id": "id-2", "client_secret": "secret-2"},
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(
        exceptions.PyDataCredentialsError,
        match="must contain only one of 'installed' or 'web'",
    ):
        cli.load_client_secrets(str(secrets_path))


@pytest.mark.parametrize(
    "payload",
    [
        pytest.param({"installed": None}, id="installed_null"),
        pytest.param({"web": ["not", "an", "object"]}, id="web_list"),
    ],
)
def test_load_client_secrets_raises_when_section_not_object(tmp_path, payload):
    secrets_path = tmp_path / "invalid_section.json"
    secrets_path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(
        exceptions.PyDataCredentialsError,
        match="configuration section must be a JSON object",
    ):
        cli.load_client_secrets(str(secrets_path))


@pytest.mark.parametrize(
    "section",
    [
        pytest.param({"client_secret": "super-secret-value"}, id="missing_client_id"),
        pytest.param(
            {"client_id": "", "client_secret": "super-secret-value"},
            id="empty_client_id",
        ),
        pytest.param(
            {"client_id": "   ", "client_secret": "super-secret-value"},
            id="whitespace_client_id",
        ),
        pytest.param(
            {"client_id": 123, "client_secret": "super-secret-value"},
            id="non_string_client_id",
        ),
        pytest.param(
            {"client_id": None, "client_secret": "super-secret-value"},
            id="null_client_id",
        ),
    ],
)
def test_load_client_secrets_raises_when_client_id_invalid(tmp_path, section):
    secrets_path = tmp_path / "invalid_client_id.json"
    secrets_path.write_text(json.dumps({"installed": section}), encoding="utf-8")

    with pytest.raises(
        exceptions.PyDataCredentialsError,
        match="'client_id' must be a non-empty string.",
    ) as exc_info:
        cli.load_client_secrets(str(secrets_path))

    assert "super-secret-value" not in str(exc_info.value)


@pytest.mark.parametrize(
    "section",
    [
        pytest.param({"client_id": "valid-id"}, id="missing_client_secret"),
        pytest.param(
            {"client_id": "valid-id", "client_secret": ""},
            id="empty_client_secret",
        ),
        pytest.param(
            {"client_id": "valid-id", "client_secret": "   "},
            id="whitespace_client_secret",
        ),
        pytest.param(
            {"client_id": "valid-id", "client_secret": 123},
            id="non_string_client_secret",
        ),
        pytest.param(
            {"client_id": "valid-id", "client_secret": None},
            id="null_client_secret",
        ),
    ],
)
def test_load_client_secrets_raises_when_client_secret_invalid(tmp_path, section):
    secrets_path = tmp_path / "invalid_client_secret.json"
    secrets_path.write_text(json.dumps({"installed": section}), encoding="utf-8")

    with pytest.raises(
        exceptions.PyDataCredentialsError,
        match="'client_secret' must be a non-empty string.",
    ):
        cli.load_client_secrets(str(secrets_path))


@pytest.mark.parametrize("section_name", ["installed", "web"])
def test_main_login_loads_credentials_from_client_secrets_file(
    monkeypatch, tmp_path, section_name
):
    secrets_path = tmp_path / "client_secrets.json"
    secrets_path.write_text(
        json.dumps(
            {
                section_name: {
                    "client_id": "file-client-id",
                    "client_secret": "file-client-secret",
                }
            }
        ),
        encoding="utf-8",
    )
    save_mock = mock.Mock()
    monkeypatch.setattr(auth, "save_user_credentials", save_mock)

    cli.main(
        [
            "login",
            str(tmp_path / "credentials.json"),
            "--client-secrets-file",
            str(secrets_path),
        ]
    )

    save_mock.assert_called_once_with(
        [cli.LOGIN_SCOPES_DEFAULT],
        str(tmp_path / "credentials.json"),
        client_id="file-client-id",
        client_secret="file-client-secret",
        use_local_webserver=True,
    )


def test_main_login_passes_scopes_and_nouse_local_webserver_with_secrets_file(
    monkeypatch, tmp_path
):
    secrets_path = tmp_path / "client_secrets.json"
    secrets_path.write_text(
        json.dumps(
            {
                "web": {
                    "client_id": "web-client-id",
                    "client_secret": "web-client-secret",
                }
            }
        ),
        encoding="utf-8",
    )
    save_mock = mock.Mock()
    monkeypatch.setattr(auth, "save_user_credentials", save_mock)

    cli.main(
        [
            "login",
            str(tmp_path / "credentials.json"),
            "--scopes",
            "https://www.googleapis.com/auth/bigquery,https://www.googleapis.com/auth/drive",
            "--client-secrets-file",
            str(secrets_path),
            "--nouse_local_webserver",
        ]
    )

    save_mock.assert_called_once_with(
        [
            "https://www.googleapis.com/auth/bigquery",
            "https://www.googleapis.com/auth/drive",
        ],
        str(tmp_path / "credentials.json"),
        client_id="web-client-id",
        client_secret="web-client-secret",
        use_local_webserver=False,
    )


def test_main_login_passes_inline_client_id_and_client_secret(monkeypatch, tmp_path):
    save_mock = mock.Mock()
    monkeypatch.setattr(auth, "save_user_credentials", save_mock)

    cli.main(
        [
            "login",
            str(tmp_path / "credentials.json"),
            "--client_id",
            "inline-client-id",
            "--client_secret",
            "inline-client-secret",
        ]
    )

    save_mock.assert_called_once_with(
        [cli.LOGIN_SCOPES_DEFAULT],
        str(tmp_path / "credentials.json"),
        client_id="inline-client-id",
        client_secret="inline-client-secret",
        use_local_webserver=True,
    )


def test_main_login_uses_default_client_credentials_when_omitted(monkeypatch, tmp_path):
    save_mock = mock.Mock()
    monkeypatch.setattr(auth, "save_user_credentials", save_mock)

    cli.main(["login", str(tmp_path / "credentials.json")])

    save_mock.assert_called_once_with(
        [cli.LOGIN_SCOPES_DEFAULT],
        str(tmp_path / "credentials.json"),
        client_id=None,
        client_secret=None,
        use_local_webserver=True,
    )


@pytest.mark.parametrize(
    "extra_args",
    [
        pytest.param(["--client_id", "inline-id"], id="with_client_id"),
        pytest.param(["--client_secret", "inline-secret"], id="with_client_secret"),
        pytest.param(
            ["--client_id", "inline-id", "--client_secret", "inline-secret"],
            id="with_both",
        ),
    ],
)
def test_main_login_rejects_client_secrets_file_combined_with_inline_flags(
    monkeypatch, capsys, tmp_path, extra_args
):
    secrets_path = tmp_path / "client_secrets.json"
    secrets_path.write_text(
        json.dumps(
            {
                "installed": {
                    "client_id": "file-client-id",
                    "client_secret": "file-client-secret",
                }
            }
        ),
        encoding="utf-8",
    )
    save_mock = mock.Mock()
    monkeypatch.setattr(auth, "save_user_credentials", save_mock)

    with pytest.raises(SystemExit) as exc_info:
        cli.main(
            [
                "login",
                str(tmp_path / "credentials.json"),
                "--client-secrets-file",
                str(secrets_path),
                *extra_args,
            ]
        )

    assert exc_info.value.code == 2
    stderr = capsys.readouterr().err
    assert "usage: python -m pydata_google_auth login" in stderr
    assert (
        "--client-secrets-file cannot be used with --client_id or --client_secret."
        in stderr
    )
    save_mock.assert_not_called()


@pytest.mark.parametrize(
    ("client_id", "client_secret"),
    [
        pytest.param("inline-id", None, id="with_client_id"),
        pytest.param(None, "inline-secret", id="with_client_secret"),
        pytest.param("inline-id", "inline-secret", id="with_both"),
    ],
)
def test_resolve_client_credentials_raises_when_file_combined_with_inline_args(
    client_id, client_secret
):
    args = argparse.Namespace(
        client_id=client_id,
        client_secret=client_secret,
        client_secrets_file="client_secrets.json",
    )

    with pytest.raises(
        exceptions.PyDataCredentialsError,
        match="--client-secrets-file cannot be used with --client_id or --client_secret.",
    ):
        cli.resolve_client_credentials(args)


def test_main_print_token_outputs_access_token(monkeypatch, capsys, tmp_path):
    fake_credentials = mock.Mock(token="fake-access-token")
    load_mock = mock.Mock(return_value=fake_credentials)
    monkeypatch.setattr(auth, "load_user_credentials", load_mock)

    cli.main(["print-token", str(tmp_path / "credentials.json")])

    load_mock.assert_called_once_with(str(tmp_path / "credentials.json"))
    assert capsys.readouterr().out == "fake-access-token\n"


def test_main_without_command_prints_error_and_help(capsys):
    cli.main([])

    captured = capsys.readouterr()
    assert 'Got unknown command "None".' in captured.err
    assert "usage: python -m pydata_google_auth" in captured.out
