"""Private module that implements a pydata-google-auth CLI tool."""

import argparse
from collections.abc import Sequence
import json
import os.path
import sys

from . import auth
from . import exceptions


_MAX_CLIENT_SECRETS_FILE_BYTES = 1024 * 1024  # 1 MB
_CONFLICTING_CLIENT_ARGS_ERROR = (
    "--client-secrets-file cannot be used with --client_id or --client_secret."
)

LOGIN_HELP = (
    "Login to Google and save user credentials as a JSON file to use as "
    "Application Default Credentials."
)
LOGIN_SCOPES_DEFAULT = "https://www.googleapis.com/auth/cloud-platform"
LOGIN_SCOPES_HELP = (
    "Comma-separated list of scopes (permissions) to request from Google. "
    "See: https://developers.google.com/identity/protocols/googlescopes for "
    f"a list of available scopes. Default: {LOGIN_SCOPES_DEFAULT}"
)
LOGIN_CLIENT_ID_HELP = (
    "(Optional, but recommended) Client ID. Use this in combination with the "
    "--client_secret argument (or use --client-secrets-file instead) to "
    "authenticate with an application other than the default (PyData Auth). "
    "This argument is required to use APIs that track billing and quotas via "
    "the application (such as Cloud Vision), rather than billing the user "
    "(such as BigQuery does)."
)
LOGIN_CLIENT_SECRET_HELP = (
    "(Optional, but recommended) Client secret. Use this in combination with "
    "the --client_id argument to authenticate with an application other than "
    "the default (PyData Auth). Prefer --client-secrets-file to load client "
    "credentials from a JSON file instead of passing the secret on the "
    "command line. This argument is required to use APIs that track billing "
    "and quotas via the application (such as Cloud Vision), rather than "
    "billing the user (such as BigQuery does)."
)
LOGIN_CLIENT_SECRETS_FILE_HELP = (
    "(Optional, but recommended) Path to a Google OAuth 2.0 client secrets "
    "JSON file (containing an 'installed' or 'web' section) to authenticate "
    "with an application other than the default (PyData Auth). Only "
    "'client_id' and 'client_secret' are read from the file; other fields "
    "such as 'redirect_uris' are ignored (use a Desktop/'installed' client "
    "for the default local webserver flow, or pre-register the redirect URI "
    "on your OAuth client). Cannot be used with --client_id or "
    "--client_secret."
)
LOGIN_USE_LOCAL_WEBSERVER_HELP = (
    "Use a local webserver for the user authentication. This starts "
    "a webserver on 127.0.0.1 with a port between 8080 and 8179, "
    "inclusive, which allows the browser to pass a token directly to the "
    "program."
)

PRINT_TOKEN_HELP = "Load a credentials JSON file and print an access token."
PRINT_TOKEN_DESCRIPTION = r"""examples:

  Download the contents of gs://your-bucket/path/to/object.txt with the Google
  Cloud Storage JSON REST API.

    curl -X GET \
        -H "Authorization: Bearer $(python -m pydata_google_auth print-token credentials.json)" \
        "https://storage.googleapis.com/storage/v1/b/your-bucket/o/path%%2Fto%%2Fobject.txt?alt=media"
"""


def _extract_client_id_and_secret(client_config: object) -> tuple[str, str]:
    if not isinstance(client_config, dict):
        raise exceptions.PyDataCredentialsError(
            "Invalid client secrets file: top-level JSON value must be an object."
        )

    has_installed = "installed" in client_config
    has_web = "web" in client_config
    if has_installed and has_web:
        raise exceptions.PyDataCredentialsError(
            "Invalid client secrets file: must contain only one of 'installed' "
            "or 'web'."
        )
    if not has_installed and not has_web:
        raise exceptions.PyDataCredentialsError(
            "Invalid client secrets file: expected an 'installed' or 'web' "
            "configuration."
        )

    section = client_config["installed"] if has_installed else client_config["web"]
    if not isinstance(section, dict):
        raise exceptions.PyDataCredentialsError(
            "Invalid client secrets file: configuration section must be a JSON "
            "object."
        )

    client_id = section.get("client_id")
    if not isinstance(client_id, str) or not client_id.strip():
        raise exceptions.PyDataCredentialsError(
            "Invalid client secrets file: 'client_id' must be a non-empty string."
        )

    client_secret = section.get("client_secret")
    if not isinstance(client_secret, str) or not client_secret.strip():
        raise exceptions.PyDataCredentialsError(
            "Invalid client secrets file: 'client_secret' "
            "must be a non-empty string."
        )

    return client_id, client_secret


def load_client_secrets(path: str) -> tuple[str, str]:
    """Load OAuth client ID and secret from a Google client secrets JSON file."""
    expanded_path = os.path.expanduser(path)
    try:
        with open(expanded_path, "rb") as secrets_file:
            raw_bytes = secrets_file.read(_MAX_CLIENT_SECRETS_FILE_BYTES + 1)
    except OSError as exc:
        raise exceptions.PyDataCredentialsError(
            f"Could not read client secrets file {path!r}: {exc.strerror or exc}"
        ) from exc

    if len(raw_bytes) > _MAX_CLIENT_SECRETS_FILE_BYTES:
        raise exceptions.PyDataCredentialsError(
            f"Client secrets file {path!r} exceeds maximum allowed size of "
            f"{_MAX_CLIENT_SECRETS_FILE_BYTES} bytes."
        )

    try:
        data = json.loads(raw_bytes.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        # Raise the exception right below and outside the try block so that
        # the file content is not displayed in the stack trace.
        pass
    else:
        return _extract_client_id_and_secret(data)

    raise exceptions.PyDataCredentialsError(
        f"Could not parse client secrets file {path!r} as valid JSON."
    )


def _has_conflicting_client_args(args: argparse.Namespace) -> bool:
    return args.client_secrets_file is not None and (
        args.client_id is not None or args.client_secret is not None
    )


def resolve_client_credentials(
    args: argparse.Namespace,
) -> tuple[str | None, str | None]:
    if _has_conflicting_client_args(args):
        raise exceptions.PyDataCredentialsError(_CONFLICTING_CLIENT_ARGS_ERROR)
    if args.client_secrets_file is not None:
        return load_client_secrets(args.client_secrets_file)
    return args.client_id, args.client_secret


def login(args: argparse.Namespace) -> None:
    scopes = args.scopes.split(",")
    client_id, client_secret = resolve_client_credentials(args)
    auth.save_user_credentials(
        scopes,
        args.destination,
        client_id=client_id,
        client_secret=client_secret,
        use_local_webserver=not args.nouse_local_webserver,
    )


def print_token(args: argparse.Namespace) -> None:
    credentials = auth.load_user_credentials(args.credentials_path)
    print(credentials.token)


def _add_login_arguments(login_parser: argparse.ArgumentParser) -> None:
    login_parser.add_argument(
        "destination", help="Path of where to save user credentials JSON file."
    )
    login_parser.add_argument(
        "--scopes", help=LOGIN_SCOPES_HELP, default=LOGIN_SCOPES_DEFAULT
    )
    login_parser.add_argument("--client_id", help=LOGIN_CLIENT_ID_HELP)
    login_parser.add_argument("--client_secret", help=LOGIN_CLIENT_SECRET_HELP)
    login_parser.add_argument(
        "--client-secrets-file", help=LOGIN_CLIENT_SECRETS_FILE_HELP
    )
    login_parser.add_argument(
        "--use_local_webserver",
        action="store_true",
        help=(
            "Ignored. Defaults to true. To disable, set "
            "--nouse_local_webserver option."
        ),
    )
    login_parser.add_argument(
        "--nouse_local_webserver",
        action="store_true",
        help=LOGIN_USE_LOCAL_WEBSERVER_HELP,
    )


def _build_parsers() -> tuple[argparse.ArgumentParser, argparse.ArgumentParser]:
    parser = argparse.ArgumentParser(
        prog="python -m pydata_google_auth",
        description="Manage credentials for Google APIs.",
    )
    subparsers = parser.add_subparsers(title="commands", dest="command")

    login_parser = subparsers.add_parser("login", help=LOGIN_HELP)
    _add_login_arguments(login_parser)

    print_token_parser = subparsers.add_parser(
        "print-token",
        help=PRINT_TOKEN_HELP,
        description=PRINT_TOKEN_DESCRIPTION,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    print_token_parser.add_argument(
        "credentials_path", help="Path of credentials JSON file."
    )

    return parser, login_parser


def main(argv: Sequence[str] | None = None) -> None:
    parser, login_parser = _build_parsers()
    args = parser.parse_args(argv)
    if args.command == "login":
        if _has_conflicting_client_args(args):
            login_parser.error(_CONFLICTING_CLIENT_ARGS_ERROR)
        login(args)
    elif args.command == "print-token":
        print_token(args)
    else:
        print(f'Got unknown command "{args.command}".', file=sys.stderr)
        parser.print_help()


if __name__ == "__main__":
    main()
