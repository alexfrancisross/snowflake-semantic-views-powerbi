"""Capture raw DESCRIBE SEMANTIC VIEW rows for the fixture views as golden JSON.

The connector's M parser (connector/src/DescribeParser.pqm) and the Streamlit
parser (streamlit/utils/sv_describe.py) are both unit-tested against these files,
so the two stay in step with what Snowflake actually returns.

Usage:
    python tests/tools/capture_describe.py            # all views in TPCH_RICH_SVS_V2
    python tests/tools/capture_describe.py SV_V2_ORDERS
"""

import json
import pathlib
import sys

from sf import connect

DATABASE = "TPCH_RICH_DB"
SCHEMA = "TPCH_RICH_SVS_V2"
OUT_DIR = pathlib.Path(__file__).resolve().parents[1] / "fixtures" / "describe"
COLUMNS = ("object_kind", "object_name", "parent_entity", "property", "property_value")


def capture(cur, view: str) -> list[dict]:
    cur.execute(f'DESCRIBE SEMANTIC VIEW "{DATABASE}"."{SCHEMA}"."{view}"')
    names = [d[0].lower() for d in cur.description]
    return [{c: row[names.index(c)] for c in COLUMNS} for row in cur.fetchall()]


def main(views: list[str]) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with connect() as conn:
        cur = conn.cursor()
        if not views:
            cur.execute(f'SHOW SEMANTIC VIEWS IN SCHEMA "{DATABASE}"."{SCHEMA}"')
            views = sorted(r[1] for r in cur.fetchall())
        for view in views:
            rows = capture(cur, view)
            path = OUT_DIR / f"{view}.json"
            path.write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"{view}: {len(rows)} rows -> {path.relative_to(OUT_DIR.parents[1])}")


if __name__ == "__main__":
    main(sys.argv[1:])
