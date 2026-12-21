"""Run the pbisv three-way DAX diff for the v3.4.0 fixture views (DAX queries 18-30).

For each view: group the queries that reference its fixture table, strip // comment lines
(the Snowflake XMLA endpoint rejects DAX that starts with comments), build an exact
mapping (fixture columns and `Sum <METRIC>` measures to view members, from SHOW SEMANTIC
...), and run `pbisv run`.

Legs: A = Power BI Desktop with tests/dax-studio/SnowflakeConnectorFixture.pbip open (Windows
only, --pbi-local auto); B = Snowflake XMLA endpoint (PBISV_XMLA_* in .env); C = SEMANTIC_VIEW()
SQL. On the Mac, pass --skip-pbi to compare B against C.

Usage (repo root):
    uv run --project ../../pbi-sv-reconcile python tests/tools/run_pbisv.py [--skip-pbi] [--out DIR]
"""

import argparse
import copy
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import snowflake.connector
import yaml

REPO = Path(__file__).resolve().parents[2]
QUERIES = REPO / "tests" / "dax-studio" / "queries"
MODEL = REPO / "tests" / "dax-studio" / "SnowflakeConnectorFixture.SemanticModel"
SCHEMA = "TPCH_RICH_DB.TPCH_RICH_SVS_V2"
# fixture table -> semantic view
TABLES = {
    "SV_V2_ORDERS": "SV_V2_ORDERS", "SV_V2_SAMPLE_VALUES": "SV_V2_SAMPLE_VALUES",
    "SV_V2_VARIABLES": "SV_V2_VARIABLES", "SV_V2_VARIABLES_PARAM": "SV_V2_VARIABLES",
    "SV_V2_SEMI_ADDITIVE": "SV_V2_SEMI_ADDITIVE", "SV_V2_MANY_TO_MANY": "SV_V2_MANY_TO_MANY",
    "SV_V2_LOD": "SV_V2_LOD", "SV_V2_IMPORTS": "SV_V2_IMPORTS",
}


def members(cur, view: str) -> dict[str, tuple[str, str]]:
    found: dict[str, tuple[str, str]] = {}
    for kind in ("DIMENSIONS", "METRICS", "FACTS"):
        cur.execute(f"SHOW SEMANTIC {kind} IN {SCHEMA}.{view}")
        cols = [d[0] for d in cur.description]
        for row in cur.fetchall():
            r = dict(zip(cols, row))
            found.setdefault(r["name"], (r["table_name"], kind[:-1]))
    return found


def exact_mapping(path: Path, view: str, view_members: dict) -> None:
    """Rewrite pbisv's generated mapping: exact entries for this view's fixture tables."""
    doc = yaml.safe_load(path.read_text())
    for key in ("columns", "measures"):
        entries = doc.get(key) or []
        for e in entries:
            if TABLES.get(e["pbi"]["table"]) != view:
                continue
            name = e["pbi"]["name"]
            measure = re.fullmatch(r"Sum (\w+) \(\w+\)", name)  # 'Sum TOTAL_REVENUE (ORDERS)'
            name = measure.group(1) if measure and measure.group(1) in view_members else name
            if name in view_members:
                table, kind = view_members[name]
                e["sv"] = {"table": table or None, "name": name, "kind": kind}
                e.update(method="manual", confidence=1.0)
                e.pop("review", None)
                e.pop("candidates", None)
        # The (parameters) table has the same members as SV_V2_VARIABLES
        if view == "SV_V2_VARIABLES":
            src = [e for e in entries if e["pbi"]["table"] == "SV_V2_VARIABLES"]
            entries = [e for e in entries if e["pbi"]["table"] != "SV_V2_VARIABLES_PARAM"]
            entries += [dict(copy.deepcopy(e), pbi={"table": "SV_V2_VARIABLES_PARAM", "name": e["pbi"]["name"]})
                        for e in src]
        doc[key] = entries
    path.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True))


def grouped_queries(work: Path) -> dict[str, Path]:
    dirs: dict[str, Path] = {}
    for q in sorted(QUERIES.glob("*.dax")):
        if not re.match(r"(1[89]|2\d|30)-", q.name):
            continue
        body = "\n".join(line for line in q.read_text().splitlines() if not line.lstrip().startswith("//"))
        table = re.search(r"(SV_V2_\w+)\[", body).group(1)
        view = TABLES[table]
        d = dirs.setdefault(view, work / "dax" / view)
        d.mkdir(parents=True, exist_ok=True)
        (d / q.name).write_text(body.strip() + "\n")
    return dirs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-pbi", action="store_true")
    ap.add_argument("--out", default=str(REPO / "tests" / "dax-studio" / "results" / "pbisv"))
    ap.add_argument("--env-file", default=str(REPO / ".env"))
    args = ap.parse_args()

    work = Path(tempfile.mkdtemp(prefix="pbisv-"))
    cur = snowflake.connector.connect(connection_name="default").cursor()
    failed = False
    for view, dax_dir in grouped_queries(work).items():
        mapping = work / f"{view}.mapping.yaml"
        base = ["pbisv", "--env-file", args.env_file]
        subprocess.run(base + ["map", "--model", str(MODEL), "--sv", f"{SCHEMA}.{view}", "--mapping", str(mapping)],
                       check=True, capture_output=True)
        exact_mapping(mapping, view, members(cur, view))
        cmd = base + ["run", "--sv", f"{SCHEMA}.{view}", "--model", str(MODEL), "--no-probes",
                      "--mapping", str(mapping), "--dax-dir", str(dax_dir), "--out", f"{args.out}/{view}"]
        cmd += ["--skip-pbi"] if args.skip_pbi else ["--pbi-local", "auto"]
        print(f"### {view}", flush=True)
        result = subprocess.run(cmd, text=True, capture_output=True)
        print("\n".join(line for line in result.stdout.splitlines() if line.strip()), flush=True)
        failed |= result.returncode != 0
    shutil.rmtree(work, ignore_errors=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
