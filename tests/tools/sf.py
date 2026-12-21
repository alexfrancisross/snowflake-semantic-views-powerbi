"""Shared Snowflake connection helper for the test tools.

Uses a named connection from ~/.snowflake/connections.toml (default: [default],
override with SV_TEST_CONNECTION). The connector reads the file itself, so any
authenticator the entry uses (PAT, key pair, SSO) works.
"""

import os

import snowflake.connector


def connect(name: str | None = None):
    return snowflake.connector.connect(
        connection_name=name or os.environ.get("SV_TEST_CONNECTION", "default"),
        server_session_keep_alive=False,
    )
