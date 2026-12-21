"""Add the v3.4.0 fixture views to the DAX Studio fixture model (SnowflakeConnectorFixture).

Uses the Streamlit TMDL generator, so the tables carry the same descriptions, display
folders and synonyms a generated PBIT would. Also adds SV_V2_VARIABLES_PARAM: the
SV_V2_VARIABLES (parameters) item called with the MinPrice M parameter, for the
variables DAX queries (18-30 in tests/dax-studio/queries).

Re-run after changing the fixture views; existing v2 tables are overwritten.

Usage (from the repo root):
    .venv/bin/python tests/tools/add_fixture_v2_tables.py
"""

import re
import sys
from pathlib import Path

from snowflake.snowpark import Session

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "streamlit"))

from utils.metadata_fetcher import get_semantic_view_metadata  # noqa: E402
from utils.tmdl_generator import generate_culture_tmdl, generate_lineage_tag, generate_table_tmdl  # noqa: E402

SERVER = "cs83279.eu-west-2.aws"
WAREHOUSE = "XSMALL"
DATABASE = "TPCH_RICH_DB"
SCHEMA = "TPCH_RICH_SVS_V2"
VIEWS = [
    "SV_V2_ORDERS", "SV_V2_SAMPLE_VALUES", "SV_V2_VARIABLES", "SV_V2_SEMI_ADDITIVE",
    "SV_V2_MANY_TO_MANY", "SV_V2_LOD", "SV_V2_IMPORTS",
]
MODEL = REPO / "tests" / "dax-studio" / "SnowflakeConnectorFixture.SemanticModel" / "definition"

PARAM_TABLE = "SV_V2_VARIABLES_PARAM"


def param_table_tmdl(variables_tmdl: str) -> str:
    """The (parameters) item with MIN_PRICE from the MinPrice parameter (CUTOFF_DATE,
    FOCUS_SEGMENT and INCLUDE_OPEN keep their defaults). Same columns and measures as
    SV_V2_VARIABLES, with the function call as its partition."""
    body = re.sub(r"(?m)^table SV_V2_VARIABLES$", f"table {PARAM_TABLE}", variables_tmdl)
    body = body.replace("'SV_V2_VARIABLES'[", f"'{PARAM_TABLE}'[").replace(" (VARIABLES)'", " (VARIABLES_PARAM)'")
    body = re.sub(r"(?m)^(\t+)lineageTag: .*$", lambda m: f"{m.group(1)}lineageTag: {generate_lineage_tag()}", body)
    head = body.split("\tpartition ", 1)[0]
    return head + f"""\tpartition {PARAM_TABLE} = m
\t\tmode: directQuery
\t\tsource =
\t\t\t\tlet
\t\t\t\t    Source = SnowflakeSemanticViews.Contents("{SERVER}", "{WAREHOUSE}", null, null, null, null, null),
\t\t\t\t    Schema = Source{{[name="{DATABASE}"]}}[Data]{{[name="{SCHEMA}"]}}[Data],
\t\t\t\t    Fn = Schema{{[name="SV_V2_VARIABLES (parameters)"]}}[Data],
\t\t\t\t    View = Fn(null, null, null, MinPrice)
\t\t\t\tin
\t\t\t\t    View

\tannotation PBI_ResultType = Table
"""


EXPRESSIONS = f"""expression MinPrice = 300000 meta [IsParameterQuery=true, Type="Number", IsParameterQueryRequired=true]
\tlineageTag: {generate_lineage_tag()}

\tannotation PBI_ResultType = Number

\tannotation PBI_NavigationStepName = Navigation
"""


def measure_name(metric: str, table: str) -> str:
    """Measure names are model-wide in Power BI, so the table is part of the name."""
    return f"Sum {metric} ({table.removeprefix('SV_V2_')})"


def with_metric_measures(table_tmdl: str, table: str, columns) -> str:
    """One explicit measure per metric column, so DAX can say [Sum TOTAL_REVENUE (ORDERS)] and pbisv
    maps it to the metric (it doesn't translate implicit SUM over a metric column)."""
    measures = "".join(
        f"\tmeasure '{measure_name(c.name, table)}' = SUM('{table}'[{c.name}])\n"
        f"\t\tlineageTag: {generate_lineage_tag()}\n\n"
        for c in columns if getattr(c, "kind", None) == "METRIC")
    return table_tmdl.replace("\tpartition ", measures + "\tpartition ", 1) if measures else table_tmdl


def main() -> None:
    session = Session.builder.config("connection_name", "default").create()
    session.sql(f"USE WAREHOUSE {WAREHOUSE}").collect()
    metadata = []
    for view in VIEWS:
        meta = get_semantic_view_metadata(session, DATABASE, SCHEMA, view)
        metadata.append(meta)
        table_tmdl = with_metric_measures(generate_table_tmdl(meta, SERVER, WAREHOUSE), view, meta.columns)
        (MODEL / "tables" / f"{view}.tmdl").write_text(table_tmdl, encoding="utf-8")
        print(f"{view}: {len(meta.columns)} columns")
    variables_tmdl = (MODEL / "tables" / "SV_V2_VARIABLES.tmdl").read_text(encoding="utf-8")
    (MODEL / "tables" / f"{PARAM_TABLE}.tmdl").write_text(param_table_tmdl(variables_tmdl), encoding="utf-8")
    (MODEL / "expressions.tmdl").write_text(EXPRESSIONS, encoding="utf-8")
    (MODEL / "cultures" / "en-US.tmdl").write_text(generate_culture_tmdl("en-US", metadata), encoding="utf-8")

    model = (MODEL / "model.tmdl").read_text(encoding="utf-8")
    for table in VIEWS + [PARAM_TABLE]:
        if f"ref table {table}\n" not in model:
            model = model.replace("\nref cultureInfo", f"ref table {table}\n\nref cultureInfo", 1)
    model = re.sub(r"\n+ref cultureInfo", "\n\nref cultureInfo", model)
    (MODEL / "model.tmdl").write_text(model, encoding="utf-8")
    session.close()


if __name__ == "__main__":
    main()
