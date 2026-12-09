import errno
from unittest import mock

import google.oauth2.credentials
import google_auth_oauthlib.flow
import pytest
import requests

from pydata_google_auth import _webserver
from pydata_google_auth import exceptions


def test_run_local_server_binds_first_port_and_forwards_kwargs():
    expected_credentials = mock.create_autospec(
        google.oauth2.credentials.Credentials, instance=True
    )
    mock_flow = mock.create_autospec(
        google_auth_oauthlib.flow.InstalledAppFlow, instance=True
    )
    mock_flow.run_local_server.return_value = expected_credentials

    credentials = _webserver.run_local_server(mock_flow, prompt="consent")

    assert credentials is expected_credentials
    mock_flow.run_local_server.assert_called_once_with(
        host="127.0.0.1", port=8080, prompt="consent"
    )


@pytest.mark.parametrize(
    "bind_error",
    [
        OSError(errno.EADDRINUSE, "Address already in use"),
        PermissionError(errno.EACCES, "Permission denied"),
    ],
)
def test_run_local_server_retries_on_port_unavailable_error(bind_error: OSError):
    expected_credentials = mock.create_autospec(
        google.oauth2.credentials.Credentials, instance=True
    )
    mock_flow = mock.create_autospec(
        google_auth_oauthlib.flow.InstalledAppFlow, instance=True
    )
    mock_flow.run_local_server.side_effect = [bind_error, expected_credentials]

    credentials = _webserver.run_local_server(mock_flow)

    assert credentials is expected_credentials
    assert mock_flow.run_local_server.call_args_list == [
        mock.call(host="127.0.0.1", port=8080),
        mock.call(host="127.0.0.1", port=8081),
    ]


def test_run_local_server_binds_last_port_in_range():
    expected_credentials = mock.create_autospec(
        google.oauth2.credentials.Credentials, instance=True
    )
    mock_flow = mock.create_autospec(
        google_auth_oauthlib.flow.InstalledAppFlow, instance=True
    )
    mock_flow.run_local_server.side_effect = [
        OSError(errno.EADDRINUSE, "Address already in use")
    ] * 99 + [expected_credentials]

    credentials = _webserver.run_local_server(mock_flow)

    assert credentials is expected_credentials
    assert mock_flow.run_local_server.call_count == 100
    assert mock_flow.run_local_server.call_args == mock.call(
        host="127.0.0.1", port=8179
    )


def test_run_local_server_raises_when_all_ports_unavailable():
    bind_error = OSError(errno.EADDRINUSE, "Address already in use")
    mock_flow = mock.create_autospec(
        google_auth_oauthlib.flow.InstalledAppFlow, instance=True
    )
    mock_flow.run_local_server.side_effect = bind_error

    with pytest.raises(exceptions.PyDataConnectionError) as exc_info:
        _webserver.run_local_server(mock_flow)

    assert exc_info.value.__cause__ is bind_error
    assert mock_flow.run_local_server.call_args_list == [
        mock.call(host="127.0.0.1", port=port) for port in range(8080, 8180)
    ]


@pytest.mark.parametrize(
    "error",
    [
        OSError(errno.EADDRNOTAVAIL, "Cannot assign requested address"),
        PermissionError(errno.EACCES, "Permission denied", "/etc/ssl/certs/ca.pem"),
        requests.exceptions.ConnectionError("token exchange failed"),
        OSError("unexpected error without errno"),
        RuntimeError("unexpected non-OS error"),
    ],
)
def test_run_local_server_propagates_non_port_bind_errors(error: Exception):
    mock_flow = mock.create_autospec(
        google_auth_oauthlib.flow.InstalledAppFlow, instance=True
    )
    mock_flow.run_local_server.side_effect = error

    with pytest.raises(type(error)) as exc_info:
        _webserver.run_local_server(mock_flow)

    assert exc_info.value is error
    mock_flow.run_local_server.assert_called_once_with(host="127.0.0.1", port=8080)
