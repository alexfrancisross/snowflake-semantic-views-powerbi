"""Phase 0 probes: record how Snowflake handles the query shapes the v3.4.0 features need.

Each probe runs one statement and records success (with the first rows) or the error
code and message. Results go to tests/fixtures/phase0_probes.json and feed
tests/sv-feature-matrix.md.

Usage:
    python tests/tools/phase0_probes.py
"""

import json
import pathlib

from sf import connect

V2 = "TPCH_RICH_DB.TPCH_RICH_SVS_V2"
OUT = pathlib.Path(__file__).resolve().parents[1] / "fixtures" / "phase0_probes.json"

PROBES = {
    # Named filters in the standard SQL (AGG) path
    "filter_std_sql_qualified": f'SELECT "ORDER_STATUS", AGG("TOTAL_REVENUE") FROM {V2}.SV_V2_ORDERS WHERE ORDERS.URGENT_ONLY GROUP BY 1 ORDER BY 1',
    "filter_std_sql_quoted": f'SELECT "ORDER_STATUS", AGG("TOTAL_REVENUE") FROM {V2}.SV_V2_ORDERS WHERE "URGENT_ONLY" GROUP BY 1 ORDER BY 1',
    "filter_std_sql_eq_true": f'SELECT "ORDER_STATUS", AGG("TOTAL_REVENUE") FROM {V2}.SV_V2_ORDERS WHERE "URGENT_ONLY" = TRUE GROUP BY 1 ORDER BY 1',
    "filter_std_sql_not": f'SELECT "ORDER_STATUS", AGG("TOTAL_REVENUE") FROM {V2}.SV_V2_ORDERS WHERE NOT "URGENT_ONLY" GROUP BY 1 ORDER BY 1',
    "filter_std_sql_dim_filter": f'SELECT "ORDER_STATUS", AGG("TOTAL_REVENUE") FROM {V2}.SV_V2_ORDERS WHERE "IS_OPEN" GROUP BY 1 ORDER BY 1',
    "filter_std_sql_select_filter_col": f'SELECT "URGENT_ONLY", AGG("TOTAL_REVENUE") FROM {V2}.SV_V2_ORDERS GROUP BY 1',
    # Named filters in SEMANTIC_VIEW()
    "filter_sv_clause": f"SELECT * FROM SEMANTIC_VIEW({V2}.SV_V2_ORDERS DIMENSIONS ORDERS.ORDER_STATUS METRICS ORDERS.TOTAL_REVENUE WHERE ORDERS.URGENT_ONLY) ORDER BY 1",
    "filter_sv_clause_not": f"SELECT * FROM SEMANTIC_VIEW({V2}.SV_V2_ORDERS DIMENSIONS ORDERS.ORDER_STATUS METRICS ORDERS.TOTAL_REVENUE WHERE NOT ORDERS.URGENT_ONLY) ORDER BY 1",
    "filter_sv_clause_two": f"SELECT * FROM SEMANTIC_VIEW({V2}.SV_V2_ORDERS DIMENSIONS ORDERS.ORDER_STATUS METRICS ORDERS.TOTAL_REVENUE WHERE ORDERS.URGENT_ONLY AND ORDERS.HIGH_VALUE AND CUSTOMER.MARKET_SEGMENT = 'BUILDING') ORDER BY 1",
    # SEMANTIC_VIEW() inside the connector's outer wrapper
    "sv_clause_in_wrapper": f'SELECT * FROM (SELECT * FROM SEMANTIC_VIEW({V2}.SV_V2_ORDERS DIMENSIONS ORDERS.ORDER_STATUS, REGION.REGION_NAME METRICS ORDERS.TOTAL_REVENUE WHERE ORDERS.URGENT_ONLY)) AS "_" WHERE "TOTAL_REVENUE" > 0 ORDER BY 3 DESC LIMIT 3',
    "sv_clause_outer_group": f'SELECT "REGION_NAME", SUM("TOTAL_REVENUE") FROM (SELECT * FROM SEMANTIC_VIEW({V2}.SV_V2_ORDERS DIMENSIONS ORDERS.ORDER_STATUS, REGION.REGION_NAME METRICS ORDERS.TOTAL_REVENUE)) AS "_" GROUP BY 1 ORDER BY 1',
    "sv_clause_facts": f"SELECT * FROM SEMANTIC_VIEW({V2}.SV_V2_ORDERS FACTS ORDERS.ORDER_PRICE DIMENSIONS ORDERS.ORDER_STATUS WHERE ORDERS.URGENT_ONLY) LIMIT 3",
    # Variables
    "vars_defaults_std_sql": f'SELECT "PRICE_TIER", AGG("TOTAL_REVENUE") FROM {V2}.SV_V2_VARIABLES GROUP BY 1 ORDER BY 1',
    # Variables as FROM-clause arguments in standard SQL (what the connector emits since 2026-12-18)
    "vars_table_function": f'SELECT "PRICE_TIER", AGG("TOTAL_REVENUE") FROM {V2}.SV_V2_VARIABLES("MIN_PRICE" => 250000::NUMBER(38,0)) GROUP BY 1 ORDER BY 1',
    "vars_table_function_fact_with_dim": f'SELECT "PRICE_TIER", SUM("ORDER_PRICE") FROM {V2}.SV_V2_VARIABLES("MIN_PRICE" => 250000) GROUP BY 1 ORDER BY 1',
    "vars_keyword_std_sql": f'SELECT "PRICE_TIER", AGG("TOTAL_REVENUE") FROM {V2}.SV_V2_VARIABLES VARIABLES MIN_PRICE => 250000 GROUP BY 1',
    "vars_set_all_types": f"SELECT * FROM SEMANTIC_VIEW({V2}.SV_V2_VARIABLES DIMENSIONS ORDERS.PRICE_TIER, ORDERS.ERA, CUSTOMER.IS_FOCUS_SEGMENT METRICS ORDERS.TOTAL_REVENUE, ORDERS.OPEN_AWARE_COUNT VARIABLES MIN_PRICE => 250000, CUTOFF_DATE => '1996-06-30'::DATE, FOCUS_SEGMENT => 'O''Brien', INCLUDE_OPEN => FALSE) ORDER BY 1, 2, 3",
    "vars_date_literal_no_cast": f"SELECT * FROM SEMANTIC_VIEW({V2}.SV_V2_VARIABLES DIMENSIONS ORDERS.ERA METRICS ORDERS.TOTAL_REVENUE VARIABLES CUTOFF_DATE => DATE '1996-06-30') ORDER BY 1",
    "vars_null_value": f"SELECT * FROM SEMANTIC_VIEW({V2}.SV_V2_VARIABLES DIMENSIONS ORDERS.PRICE_TIER METRICS ORDERS.TOTAL_REVENUE VARIABLES MIN_PRICE => NULL) ORDER BY 1",
    "vars_with_where": f"SELECT * FROM SEMANTIC_VIEW({V2}.SV_V2_VARIABLES DIMENSIONS CUSTOMER.MARKET_SEGMENT METRICS ORDERS.TOTAL_REVENUE WHERE CUSTOMER.MARKET_SEGMENT = FOCUS_SEGMENT VARIABLES FOCUS_SEGMENT => 'MACHINERY')",
    "required_var_missing_std_sql": f'SELECT "ORDER_STATUS", AGG("YEAR_REVENUE") FROM {V2}.SV_V2_REQUIRED_VAR GROUP BY 1',
    "required_var_missing_sv_clause": f"SELECT * FROM SEMANTIC_VIEW({V2}.SV_V2_REQUIRED_VAR DIMENSIONS ORDERS.ORDER_STATUS METRICS ORDERS.YEAR_REVENUE)",
    "required_var_set": f"SELECT * FROM SEMANTIC_VIEW({V2}.SV_V2_REQUIRED_VAR DIMENSIONS ORDERS.ORDER_STATUS METRICS ORDERS.YEAR_REVENUE VARIABLES TARGET_YEAR => 1995) ORDER BY 1",
    "dims_only_metadata_required_var": f'SELECT "ORDER_STATUS" FROM {V2}.SV_V2_REQUIRED_VAR GROUP BY 1 LIMIT 0',
    # Grain errors and FOR METRIC
    "grain_error_std_sql": f'SELECT "ORDER_STATUS", AGG("CUSTOMER_COUNT") FROM {V2}.SV_V2_ORDERS GROUP BY 1',
    "grain_error_sv_clause": f"SELECT * FROM SEMANTIC_VIEW({V2}.SV_V2_ORDERS DIMENSIONS ORDERS.ORDER_STATUS METRICS CUSTOMER.CUSTOMER_COUNT)",
    "show_dims_for_metric": f"SHOW SEMANTIC DIMENSIONS IN {V2}.SV_V2_ORDERS FOR METRIC CUSTOMER_COUNT",
    "show_dims_for_metric_qualified": f"SHOW SEMANTIC DIMENSIONS IN {V2}.SV_V2_ORDERS FOR METRIC CUSTOMER.CUSTOMER_COUNT",
    # SHOW output shape (what the connector already reads)
    "show_dimensions_shape": f"SHOW SEMANTIC DIMENSIONS IN {V2}.SV_V2_ORDERS",
    "show_metrics_shape": f"SHOW SEMANTIC METRICS IN {V2}.SV_V2_ORDERS",
    "show_facts_shape": f"SHOW SEMANTIC FACTS IN {V2}.SV_V2_ORDERS",
    # IMPORTS
    "imports_show_dimensions": f"SHOW SEMANTIC DIMENSIONS IN {V2}.SV_V2_IMPORTS",
    "imports_show_metrics": f"SHOW SEMANTIC METRICS IN {V2}.SV_V2_IMPORTS",
    "imports_std_sql": f'SELECT "MARKET_SEGMENT", AGG("TOTAL_REVENUE"), AGG("CUSTOMER_COUNT") FROM {V2}.SV_V2_IMPORTS GROUP BY 1 ORDER BY 1',
    "imports_sv_clause": f"SELECT * FROM SEMANTIC_VIEW({V2}.SV_V2_IMPORTS DIMENSIONS CUSTOMER.MARKET_SEGMENT METRICS ORDERS.TOTAL_REVENUE, CUSTOMER.CUSTOMER_COUNT) ORDER BY 1",
    # Ad-hoc WITH ... AS SEMANTIC VIEW (PrPr)
    "adhoc_with_sv": "WITH QUICK_SV AS SEMANTIC VIEW TABLES (O AS TPCH_RICH_DB.TPCH_RICH_TABLES.ORDERS PRIMARY KEY (O_ORDERKEY)) DIMENSIONS (O.STATUS AS O_ORDERSTATUS) METRICS (O.REVENUE AS SUM(O_TOTALPRICE)) SELECT * FROM SEMANTIC_VIEW(QUICK_SV DIMENSIONS O.STATUS METRICS O.REVENUE) ORDER BY 1",
    "adhoc_with_sv_limit0": "WITH QUICK_SV AS SEMANTIC VIEW TABLES (O AS TPCH_RICH_DB.TPCH_RICH_TABLES.ORDERS PRIMARY KEY (O_ORDERKEY)) METRICS (O.REVENUE AS SUM(O_TOTALPRICE)) SELECT * FROM SEMANTIC_VIEW(QUICK_SV METRICS O.REVENUE) LIMIT 0",
    # Preview and GA regression shapes through the standard SQL path
    "lod_std_sql": f'SELECT "MARKET_SEGMENT", AGG("AVG_ORDERS_PER_CUSTOMER") FROM {V2}.SV_V2_LOD GROUP BY 1 ORDER BY 1',
    "semi_additive_std_sql": f'SELECT "REGION_NAME", AGG("CLOSING_BALANCE"), AGG("SUMMED_BALANCE") FROM {V2}.SV_V2_SEMI_ADDITIVE GROUP BY 1 ORDER BY 1',
    "m2m_std_sql": f'SELECT "MARKET_SEGMENT", AGG("CUSTOMER_COUNT"), AGG("TARGET_TOTAL") FROM {V2}.SV_V2_MANY_TO_MANY GROUP BY 1 ORDER BY 1',
    "range_std_sql": f'SELECT "PERIOD_NAME", AGG("ORDER_COUNT") FROM {V2}.SV_V2_RANGE GROUP BY 1 ORDER BY 1 LIMIT 3',
    "using_std_sql": f'SELECT "YEAR_MONTH", AGG("SHIPPED_QTY"), AGG("RECEIVED_QTY") FROM {V2}.SV_V2_USING GROUP BY 1 ORDER BY 1 LIMIT 3',
    "materialized_std_sql": f'SELECT "MARKET_SEGMENT", "ORDER_YEAR", AGG("TOTAL_REVENUE") FROM {V2}.SV_V2_MATERIALIZED GROUP BY 1, 2 ORDER BY 1, 2 LIMIT 3',
    "show_materializations": f"SHOW SEMANTIC VIEW MATERIALIZATIONS IN {V2}.SV_V2_MATERIALIZED",
    "private_fact_select": f'SELECT "ORDER_KEY_FACT" FROM {V2}.SV_V2_ORDERS LIMIT 1',
    "derived_metric_std_sql": f'SELECT "REGION_NAME", AGG("REVENUE_PER_CUSTOMER") FROM {V2}.SV_V2_ORDERS GROUP BY 1 ORDER BY 1',
    "tags_tag_references": f"SELECT TAG_NAME, TAG_VALUE, COLUMN_NAME FROM TABLE(TPCH_RICH_DB.INFORMATION_SCHEMA.TAG_REFERENCES('{V2}.SV_V2_ORDERS', 'SEMANTIC VIEW'))",
    # Connector's existing COUNT(col) row-count shape on a filter view
    "countrows_shape": f'SELECT COUNT("ORDER_STATUS") FROM (SELECT "ORDER_STATUS" FROM {V2}.SV_V2_ORDERS GROUP BY 1) AS "_"',
    # COUNT("dim") vs the null-safe COUNTROWS shape on the NULL group
    "countrows_null_group": f'SELECT "PRIORITY_OR_NULL", COUNT("PRIORITY_OR_NULL"), COUNT(IFF("PRIORITY_OR_NULL" IS NULL, 0, 1)) FROM {V2}.SV_V2_ORDERS GROUP BY 1 ORDER BY 1',
}


def run(cur, sql: str) -> dict:
    try:
        cur.execute(sql)
        cols = [d[0] for d in cur.description] if cur.description else []
        rows = cur.fetchmany(6)
        return {"ok": True, "columns": cols, "rows": [[str(v) for v in r] for r in rows]}
    except Exception as e:  # noqa: BLE001 - every outcome is a result
        return {"ok": False, "errno": getattr(e, "errno", None), "sqlstate": getattr(e, "sqlstate", None),
                "message": " ".join(str(getattr(e, "raw_msg", e)).split())[:400]}


def main() -> None:
    results = {}
    with connect() as conn:
        cur = conn.cursor()
        for name, sql in PROBES.items():
            res = run(cur, sql)
            results[name] = {"sql": sql, **res}
            if res["ok"]:
                print(f"OK   {name}: cols={res['columns'][:8]} rows={res['rows'][:3]}")
            else:
                print(f"ERR  {name}: {res['errno']} {res['message'][:220]}")
    OUT.write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
