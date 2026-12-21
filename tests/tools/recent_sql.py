"""Print recent connector-generated SQL from query history (newest first).

Usage: python tests/tools/recent_sql.py [filter-text] [--minutes N] [--limit N]

Uses INFORMATION_SCHEMA.QUERY_HISTORY_BY_USER, which has no ACCOUNT_USAGE lag. Handy to
confirm a PQTest case folded to the SQL you expect.
"""

import argparse
import warnings

warnings.filterwarnings("ignore")

from sf import connect  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("text", nargs="?", default="")
    parser.add_argument("--minutes", type=int, default=15)
    parser.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()
    with connect(None) as con:
        cur = con.cursor()
        cur.execute(
            "SELECT start_time, query_text FROM TABLE(TPCH_RICH_DB.INFORMATION_SCHEMA.QUERY_HISTORY_BY_USER("
            "END_TIME_RANGE_START => DATEADD(MINUTE, -%s, CURRENT_TIMESTAMP()), RESULT_LIMIT => 1000)) "
            "WHERE query_tag ILIKE '%%SnowflakeSemanticViews%%' AND query_text ILIKE %s "
            "AND query_text NOT ILIKE 'ALTER SESSION%%' ORDER BY start_time DESC LIMIT %s",
            (args.minutes, f"%{args.text}%", args.limit),
        )
        for start, text in cur.fetchall():
            print(f"{start:%H:%M:%S} {text}")


if __name__ == "__main__":
    main()
