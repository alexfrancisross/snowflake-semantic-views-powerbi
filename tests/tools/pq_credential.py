"""Build the PQTest credential JSON for a connections.toml entry and print it to stdout.

Set-PQCredential.ps1 pipes the output straight into `PQTest.exe set-credential`, so the
secret never reaches the console or disk. Supports the two connections.toml shapes the
suite meets:
  - password (a PAT)             -> UsernamePassword
  - private_key_file (key pair)  -> KeyPair (the connector's KeyPair auth kind)

Usage:
    python tests/tools/pq_credential.py [connection_name] [--describe]

--describe prints only the auth kind and key names (no secret values).
"""

import json
import pathlib
import sys
import tomllib

TOML = pathlib.Path.home() / ".snowflake" / "connections.toml"


def build(conn: dict) -> dict:
    if conn.get("password"):
        kind = "UsernamePassword"
        props = {"Username": conn["user"], "Password": conn["password"]}
    elif conn.get("private_key_file") or conn.get("private_key_path"):
        key_path = pathlib.Path(conn.get("private_key_file") or conn["private_key_path"]).expanduser()
        kind = "KeyPair"
        props = {"Username": conn["user"], "privatekey": key_path.read_text(encoding="utf-8")}
        passphrase = conn.get("private_key_file_pwd") or conn.get("private_key_passphrase")
        if passphrase:
            props["passphrase"] = passphrase
    else:
        raise SystemExit("connection has neither password (PAT) nor private_key_file")
    return {"AuthenticationKind": kind, "AuthenticationProperties": props, "PrivacySetting": "None", "Permissions": []}


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    name = args[0] if args else "default"
    with open(TOML, "rb") as f:
        conn = tomllib.load(f)[name]
    payload = build(conn)
    if "--describe" in sys.argv:
        print(json.dumps({"connection": name, "keys": sorted(conn), "kind": payload["AuthenticationKind"],
                          "account": conn.get("account"), "warehouse": conn.get("warehouse")}))
    else:
        print(json.dumps(payload))


if __name__ == "__main__":
    main()
