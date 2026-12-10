from unittest import mock

import base64
import builtins
import hashlib
import urllib.parse

import google.auth
import google.auth.credentials
import google.oauth2.credentials
from google_auth_oauthlib import flow as oauthlib_flow
import pytest
import requests_oauthlib

from google.oauth2 import service_account
from pydata_google_auth import exceptions
import pydata_google_auth.cache


TEST_SCOPES = ["https://www.googleapis.com/auth/cloud-platform"]


class FakeCredentials:
    @property
    def valid(self):
        return True


@pytest.fixture
def module_under_test():
    from pydata_google_auth import auth

    return auth


def test_default_returns_google_auth_credentials(monkeypatch, module_under_test):
    def mock_default_credentials(scopes=None, request=None):
        return (
            mock.create_autospec(google.auth.credentials.Credentials),
            "default-project",
        )

    monkeypatch.setattr(google.auth, "default", mock_default_credentials)

    credentials, project = module_under_test.default(TEST_SCOPES)
    assert project == "default-project"
    assert credentials is not None


def test_default_loads_user_credentials(monkeypatch, module_under_test):
    from pydata_google_auth import cache

    def mock_default_credentials(scopes=None, request=None):
        return (None, None)

    monkeypatch.setattr(google.auth, "default", mock_default_credentials)

    mock_cache = mock.create_autospec(cache.CredentialsCache)
    mock_user_credentials = mock.create_autospec(google.oauth2.credentials.Credentials)
    mock_cache.load.return_value = mock_user_credentials

    credentials, project = module_under_test.default(
        TEST_SCOPES, credentials_cache=mock_cache
    )
    assert project is None
    assert credentials is mock_user_credentials


def test_get_user_credentials_tries_colab_first(monkeypatch, module_under_test):
    colab_auth_module = mock.Mock()
    try_colab_auth_import = mock.Mock(return_value=colab_auth_module)
    monkeypatch.setattr(
        module_under_test, "try_colab_auth_import", try_colab_auth_import
    )
    default_credentials = mock.create_autospec(google.auth.credentials.Credentials)
    default_call_times = 0

    # Can't use a Mock because we want to check authenticate_user.
    def mock_default(scopes=None, request=None):
        nonlocal default_call_times
        default_call_times += 1

        # Make sure colab auth is called first.
        colab_auth_module.authenticate_user.assert_called_once_with()

        return (
            default_credentials,
            "colab-project",  # In reality, often None.
        )

    monkeypatch.setattr(google.auth, "default", mock_default)

    credentials = module_under_test.get_user_credentials(TEST_SCOPES)

    assert credentials is default_credentials
    assert default_call_times == 1


def test_get_user_credentials_skips_colab_if_no_colab(monkeypatch, module_under_test):
    try_colab_auth_import = mock.Mock(return_value=None)
    monkeypatch.setattr(
        module_under_test, "try_colab_auth_import", try_colab_auth_import
    )
    credentials_cache = mock.create_autospec(pydata_google_auth.cache.CredentialsCache)
    loaded_credentials = mock.Mock()
    credentials_cache.load.return_value = loaded_credentials

    credentials = module_under_test.get_user_credentials(
        TEST_SCOPES,
        credentials_cache=credentials_cache,
    )

    assert credentials is loaded_credentials


def test_load_service_account_credentials(monkeypatch, tmp_path, module_under_test):
    creds_path = str(tmp_path / "creds.json")
    with open(creds_path, "w") as stream:
        stream.write("{}")

    fake_creds = FakeCredentials()
    mock_service = mock.create_autospec(service_account.Credentials)
    mock_service.from_service_account_info.return_value = fake_creds
    monkeypatch.setattr(service_account, "Credentials", mock_service)

    creds = module_under_test.load_service_account_credentials(creds_path)
    assert creds is fake_creds


def test_load_user_credentials_raises_when_file_doesnt_exist(module_under_test):
    with pytest.raises(exceptions.PyDataCredentialsError):
        module_under_test.load_user_credentials("path/not/found.json")


def test_load_service_account_credentials_raises_when_file_doesnt_exist(
    module_under_test,
):
    with pytest.raises(exceptions.PyDataCredentialsError):
        module_under_test.load_service_account_credentials("path/not/found.json")


def test_oauth_flow_and_transport_offline_contract(module_under_test):
    import google.auth.transport.requests
    from google_auth_oauthlib import flow

    client_config = {
        "installed": {
            "client_id": "test-client-id.apps.googleusercontent.com",
            "client_secret": "test-client-secret",
            "redirect_uris": [module_under_test.WEBAPP_REDIRECT_URI],
            "auth_uri": module_under_test.GOOGLE_AUTH_URI,
            "token_uri": module_under_test.GOOGLE_TOKEN_URI,
        }
    }
    app_flow = flow.InstalledAppFlow.from_client_config(
        client_config,
        scopes=TEST_SCOPES,
        redirect_uri=module_under_test.WEBAPP_REDIRECT_URI,
    )
    auth_url, state = app_flow.authorization_url(**module_under_test.AUTH_URI_KWARGS)
    assert auth_url.startswith(module_under_test.GOOGLE_AUTH_URI)
    assert "test-client-id" in auth_url
    assert state

    request = google.auth.transport.requests.Request()
    assert callable(request)


@pytest.mark.parametrize("use_local_webserver", [True, False])
def test_get_user_credentials_enables_pkce(
    monkeypatch, module_under_test, use_local_webserver
):
    monkeypatch.setattr(module_under_test, "try_colab_auth_import", lambda: None)
    credentials_cache = mock.create_autospec(pydata_google_auth.cache.CredentialsCache)
    credentials_cache.load.return_value = None

    captured_flow = None
    fake_creds = FakeCredentials()

    def capture_flow(app_flow, **kwargs):
        nonlocal captured_flow
        captured_flow = app_flow
        return fake_creds

    monkeypatch.setattr(module_under_test._webserver, "run_local_server", capture_flow)
    monkeypatch.setattr(module_under_test, "_run_webapp", capture_flow)

    with mock.patch.object(
        module_under_test.flow.InstalledAppFlow,
        "from_client_config",
        wraps=oauthlib_flow.InstalledAppFlow.from_client_config,
    ) as from_client_config:
        credentials = module_under_test.get_user_credentials(
            TEST_SCOPES,
            credentials_cache=credentials_cache,
            use_local_webserver=use_local_webserver,
        )

    assert credentials is fake_creds
    from_client_config.assert_called_once()
    assert from_client_config.call_args.kwargs["autogenerate_code_verifier"] is True
    assert captured_flow.autogenerate_code_verifier is True


def test_get_user_credentials_webapp_sends_pkce_challenge_and_verifier(
    monkeypatch, capsys, module_under_test
):
    monkeypatch.setattr(module_under_test, "try_colab_auth_import", lambda: None)
    monkeypatch.setattr(builtins, "input", lambda _: "fake-auth-code")
    credentials_cache = mock.create_autospec(pydata_google_auth.cache.CredentialsCache)
    credentials_cache.load.return_value = None
    fake_creds = FakeCredentials()
    fetch_token_kwargs = {}

    def fake_fetch_token(self, token_url, **token_kwargs):
        fetch_token_kwargs.update(token_kwargs)
        return {"access_token": "fake-token"}

    monkeypatch.setattr(
        requests_oauthlib.OAuth2Session, "fetch_token", fake_fetch_token
    )
    monkeypatch.setattr(
        oauthlib_flow.Flow,
        "credentials",
        property(lambda self: fake_creds),
    )

    credentials = module_under_test.get_user_credentials(
        TEST_SCOPES,
        credentials_cache=credentials_cache,
        use_local_webserver=False,
    )

    assert credentials is fake_creds
    code_verifier = fetch_token_kwargs["code_verifier"]
    assert code_verifier

    printed = capsys.readouterr().out
    auth_url = printed.strip().split(": ", 1)[1]
    query = urllib.parse.parse_qs(urllib.parse.urlparse(auth_url).query)
    expected_challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(code_verifier.encode()).digest())
        .decode()
        .rstrip("=")
    )
    assert query["code_challenge_method"] == ["S256"]
    assert query["code_challenge"] == [expected_challenge]


def test_get_user_credentials_without_local_webserver_uses_auth_bigquery_dev_redirect(
    monkeypatch,
    capsys,
    module_under_test,
):
    monkeypatch.setattr(module_under_test, "try_colab_auth_import", lambda: None)
    monkeypatch.setattr(builtins, "input", lambda _: "fake-auth-code")
    credentials_cache = mock.create_autospec(pydata_google_auth.cache.CredentialsCache)
    credentials_cache.load.return_value = None
    fake_creds = FakeCredentials()
    monkeypatch.setattr(
        requests_oauthlib.OAuth2Session,
        "fetch_token",
        lambda self, token_url, **token_kwargs: {"access_token": "fake-token"},
    )
    monkeypatch.setattr(
        oauthlib_flow.Flow,
        "credentials",
        property(lambda self: fake_creds),
    )

    module_under_test.get_user_credentials(
        TEST_SCOPES,
        credentials_cache=credentials_cache,
        use_local_webserver=False,
    )

    printed = capsys.readouterr().out
    auth_url = printed.strip().split(": ", 1)[1]
    query = urllib.parse.parse_qs(urllib.parse.urlparse(auth_url).query)
    assert query["redirect_uri"] == ["https://auth.bigquery.dev/oauth.html"]
