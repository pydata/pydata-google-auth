"""Helpers for running a local webserver to receive authorization code."""

import errno
from typing import Any

import google.oauth2.credentials
import google_auth_oauthlib.flow

from pydata_google_auth import exceptions


def _is_port_unavailable_error(exc: OSError) -> bool:
    """Return whether ``exc`` indicates a bind failure on an unavailable port."""
    return exc.errno in {errno.EADDRINUSE, errno.EACCES} and exc.filename is None


def run_local_server(
    app_flow: google_auth_oauthlib.flow.InstalledAppFlow,
    **kwargs: Any,
) -> google.oauth2.credentials.Credentials:
    """Run local webserver installed app flow on the first available port.

    Attempts to bind ``app_flow`` directly to each port from 8080 to 8179,
    inclusive, on ``127.0.0.1`` without probing the port first, avoiding
    TOCTOU races between checking a port and starting the server.

    Parameters
    ----------
    app_flow : google_auth_oauthlib.flow.InstalledAppFlow
        Installed application flow to fetch user credentials.
    **kwargs
        Additional keyword arguments forwarded to
        ``app_flow.run_local_server``.

    Returns
    -------
    google.oauth2.credentials.Credentials
        User credentials from installed application flow.

    Raises
    ------
    pydata_google_auth.exceptions.PyDataConnectionError
        If no port can be bound in the range from 8080 to 8179, inclusive.
    """
    # Use the IPv4 loopback literal per RFC 8252 Section 7.3 instead of
    # "localhost" so dual-stack browsers cannot resolve localhost to ::1
    loopback_ip = "127.0.0.1"
    last_error: OSError | None = None

    for port in range(8080, 8180):
        try:
            return app_flow.run_local_server(host=loopback_ip, port=port, **kwargs)
        except OSError as exc:
            if not _is_port_unavailable_error(exc):
                raise
            last_error = exc

    raise exceptions.PyDataConnectionError("Could not find open port.") from last_error
