"""Semantic view descriptions, display folders and synonyms in the generated models."""

import json

import pytest

from conftest import DESCRIBE_GOLDENS
from utils import metadata_fetcher, pbit_generator, sv_describe, tmdl_generator
from utils.metadata_fetcher import ColumnMetadata, SemanticViewMetadata, TableMetadata


def sample_view() -> SemanticViewMetadata:
    return SemanticViewMetadata(
        database="TPCH_RICH_DB",
        schema="TPCH_RICH_SVS_V2",
        view="SV_V2_ORDERS",
        object_type="SEMANTIC_VIEW",
        table_metadata=TableMetadata(comment="Orders view. Tables: ORDERS (PK O_ORDERKEY)"),
        columns=[
            ColumnMetadata(name="ORDER_STATUS", data_type="VARCHAR(1)", kind="DIMENSION",
                           description="[Dimension · ORDERS] Order status · Synonyms: status",
                           source_column="ORDER_STATUS", logical_table="ORDERS", synonyms=["status"],
                           sample_values=["F", "O", "P"], is_enum=True),
            ColumnMetadata(name="ORDER_YEAR", data_type="NUMBER(4,0)", kind="DIMENSION",
                           source_column="ORDER_YEAR", logical_table="ORDERS",
                           sample_values=[1992, 1993], is_enum=True),
            ColumnMetadata(name="TOTAL_REVENUE", data_type="NUMBER(24,2)", kind="METRIC",
                           description="[Metric · ORDERS] Total order value",
                           source_column="TOTAL_REVENUE", logical_table="ORDERS", synonyms=["sales", "revenue"]),
            ColumnMetadata(name="REVENUE_PER_CUSTOMER", data_type="NUMBER(30,8)", kind="METRIC",
                           source_column="REVENUE_PER_CUSTOMER", logical_table=""),
        ],
    )


def test_column_tmdl_has_description_and_folder():
    tmdl = tmdl_generator.generate_column_tmdl_no_indent(sample_view().columns[0])
    lines = tmdl.splitlines()
    assert lines[0] == "\t/// [Dimension · ORDERS] Order status · Synonyms: status"
    assert lines[1] == "\tcolumn ORDER_STATUS"
    assert "\t\tdisplayFolder: ORDERS" in lines


def test_enum_dimension_not_summed():
    tmdl = tmdl_generator.generate_column_tmdl_no_indent(sample_view().columns[1])
    assert "\t\tsummarizeBy: none" in tmdl.splitlines()


def test_derived_metric_folder():
    assert sv_describe.display_folder(sample_view().columns[3]) == "Derived metrics"
    plain = ColumnMetadata(name="C", data_type="TEXT", kind="COLUMN")
    assert sv_describe.display_folder(plain) is None


def test_table_tmdl_description():
    tmdl = tmdl_generator.generate_table_tmdl(sample_view(), "acct.snowflakecomputing.com", "WH")
    assert tmdl.startswith("/// Orders view. Tables: ORDERS (PK O_ORDERKEY)\ntable SV_V2_ORDERS")


def test_culture_tmdl_linguistic_synonyms():
    culture = tmdl_generator.generate_culture_tmdl("en-US", [sample_view()])
    assert culture.startswith("cultureInfo en-US\n\n\tlinguisticMetadata =\n")
    assert "\t\tcontentType: json" in culture
    body = "\n".join(line[3:] for line in culture.splitlines() if line.startswith("\t\t\t"))
    content = json.loads(body)
    terms = content["Entities"]["sv_v2_orders.total_revenue"]["Terms"]
    assert {"sales": {"Type": "Noun", "State": "Authored"}} in terms
    assert content["Entities"]["sv_v2_orders.total_revenue"]["Definition"]["Binding"] == {
        "ConceptualEntity": "SV_V2_ORDERS", "ConceptualProperty": "TOTAL_REVENUE"}


def test_culture_tmdl_unchanged_without_synonyms():
    view = sample_view()
    for col in view.columns:
        col.synonyms = []
    assert tmdl_generator.generate_culture_tmdl("en-US", [view]) == "cultureInfo en-US\n\n"


def test_pbit_schema_folders_and_cultures():
    schema = json.loads(pbit_generator.generate_data_model_schema_directquery(
        [sample_view()], "acct.snowflakecomputing.com", "WH"))
    model = schema["model"]
    table = model["tables"][0]
    assert table["description"].startswith("Orders view.")
    cols = {c["name"]: c for c in table["columns"]}
    assert cols["ORDER_STATUS"]["displayFolder"] == "ORDERS"
    assert cols["ORDER_STATUS"]["description"].startswith("[Dimension · ORDERS]")
    assert cols["ORDER_YEAR"]["summarizeBy"] == "none"
    assert cols["REVENUE_PER_CUSTOMER"]["displayFolder"] == "Derived metrics"
    culture = model["cultures"][0]
    assert culture["name"] == "en-US" and culture["linguisticMetadata"]["contentType"] == "json"
    assert "sv_v2_orders.order_status" in culture["linguisticMetadata"]["content"]["Entities"]


class FakeSession:
    """Answers the SHOW / DESCRIBE queries get_semantic_view_metadata runs."""

    def __init__(self, describe_rows, show_rows):
        self.describe_rows = describe_rows
        self.show_rows = show_rows

    def sql(self, query):
        session = self

        class Result:
            def collect(self):
                q = query.upper()
                if q.startswith("DESCRIBE SEMANTIC VIEW"):
                    return session.describe_rows
                for kind in ("DIMENSIONS", "METRICS", "FACTS"):
                    if q.startswith(f"SHOW SEMANTIC {kind}"):
                        return session.show_rows.get(kind, [])
                return []

        return Result()


def show_rows_from_golden(describe_rows):
    """SHOW-style rows for the PUBLIC members in a DESCRIBE golden."""
    meta = sv_describe.to_view_meta(describe_rows)
    shows = {"DIMENSIONS": [], "METRICS": [], "FACTS": []}
    for m in meta.members.values():
        if m.access != "PUBLIC":
            continue
        shows[m.kind + "S"].append({
            "table_name": m.table, "name": m.name, "data_type": m.data_type or "VARCHAR",
            "synonyms": json.dumps(m.synonyms) if m.synonyms else None, "comment": m.comment,
            "labels": json.dumps(m.labels) if m.labels else None,
        })
    return shows


@pytest.mark.skipif(not (DESCRIBE_GOLDENS / "SV_V2_ORDERS.json").exists(),
                    reason="DESCRIBE goldens are only on the dev branch")
def test_fetcher_enriches_columns_from_describe():
    describe_rows = json.loads((DESCRIBE_GOLDENS / "SV_V2_ORDERS.json").read_text())
    session = FakeSession(describe_rows, show_rows_from_golden(describe_rows))
    fetch = metadata_fetcher.get_semantic_view_metadata.__wrapped__
    meta = fetch(session, "TPCH_RICH_DB", "TPCH_RICH_SVS_V2", "SV_V2_ORDERS")
    cols = {c.name: c for c in meta.columns}
    assert "ORDER_KEY_FACT" not in cols  # PRIVATE members never appear
    assert cols["URGENT_ONLY"].is_filter
    assert cols["URGENT_ONLY"].description == (
        "[Filter · ORDERS] Only urgent orders · Condition: O_ORDERPRIORITY = '1-URGENT'")
    assert cols["ORDER_STATUS"].synonyms == ["status", "fulfilment state"]
    assert cols["REVENUE_PER_CUSTOMER"].logical_table == ""
    assert meta.table_metadata.comment.startswith("v3.4.0 fixture: synonyms")
    assert "Filters: ORDERS.HIGH_VALUE, ORDERS.IS_OPEN, ORDERS.URGENT_ONLY" in meta.table_metadata.comment


def test_fetcher_without_describe_keeps_show_columns():
    session = FakeSession([], {"DIMENSIONS": [
        {"table_name": "ORDERS", "name": "STATUS", "data_type": "VARCHAR", "synonyms": '["state"]',
         "comment": "Order status", "labels": None}]})
    fetch = metadata_fetcher.get_semantic_view_metadata.__wrapped__
    meta = fetch(session, "DB", "SCH", "SV")
    assert [c.name for c in meta.columns] == ["STATUS"]
    assert meta.columns[0].description == "[Dimension · ORDERS] Order status · Synonyms: state"
    assert meta.view_meta.describe is False
