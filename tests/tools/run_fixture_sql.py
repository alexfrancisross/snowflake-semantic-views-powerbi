"""Run a fixture SQL script one statement at a time and report each result.

Unlike `snow sql -f`, a failing statement (for example a preview feature the
account doesn't have) doesn't stop the script. Exit code is 1 if any statement
not marked "-- PREVIEW" failed.

Usage:
    python tests/tools/run_fixture_sql.py tpch_sample_data/05_v2_features.sql
"""

import re
import sys

from sf import connect


def split_statements(text: str) -> list[tuple[str, bool]]:
    """Split on semicolons at end of line. Returns (statement, is_preview)."""
    statements = []
    preview = False
    buf = []
    for line in text.splitlines():
        stripped = line.strip()
        if not buf and stripped.startswith("-- PREVIEW"):
            preview = True
        buf.append(line)
        if stripped.endswith(";") and not stripped.startswith("--"):
            body = "\n".join(buf)
            sql = "\n".join(
                ln for ln in body.splitlines() if not ln.strip().startswith("--")
            ).strip()
            sql = re.sub(r"/\*.*?\*/", "", sql, flags=re.S).strip().rstrip(";")
            if sql:
                statements.append((sql, preview))
            buf, preview = [], False
    return statements


def main(path: str) -> int:
    with open(path, encoding="utf-8") as f:
        statements = split_statements(f.read())
    failures = 0
    with connect() as conn:
        cur = conn.cursor()
        for sql, preview in statements:
            head = " ".join(sql.split())[:90]
            try:
                cur.execute(sql)
                print(f"OK      {head}")
            except Exception as e:  # noqa: BLE001 - report every failure and continue
                tag = "PREVIEW" if preview else "FAIL"
                msg = " | ".join(str(e).splitlines()[:4]) if str(e) else type(e).__name__
                print(f"{tag:7} {head}\n        -> {msg}")
                if not preview:
                    failures += 1
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
