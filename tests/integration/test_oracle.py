"""Base-table oracle for the v3.4.0 semantic view features.

Each test runs a SQL shape the connector emits (copied from the PQTest .pqout output or a
RunUnitTests case) against the TPCH_RICH_SVS_V2 fixtures, and compares the result with
hand-written SQL over the underlying TPCH_RICH_TABLES base tables. A mismatch means
either the connector's SQL or the fixture semantics changed.

Preview-feature tests (LOD, IMPORTS, many-to-many, materializations) are named
test_preview_*; set SV_SKIP_PREVIEW=1 to skip them on accounts without the previews.

Usage:
    python tests/integration/test_oracle.py
    pytest tests/integration/test_oracle.py -v
"""

import os
import unittest
from decimal import Decimal

import snowflake.connector

CONNECTION_NAME = os.environ.get("SV_TEST_CONNECTION", "default")
SKIP_PREVIEW = os.environ.get("SV_SKIP_PREVIEW") == "1"

SVS = "TPCH_RICH_DB.TPCH_RICH_SVS_V2"
T = "TPCH_RICH_DB.TPCH_RICH_TABLES"
T2 = "TPCH_RICH_DB.TPCH_RICH_TABLES_V2"

ORDERS_TO_REGION = (
    f"{T}.ORDERS o JOIN {T}.CUSTOMER c ON o.O_CUSTKEY = c.C_CUSTKEY "
    f"JOIN {T}.NATION n ON c.C_NATIONKEY = n.N_NATIONKEY "
    f"JOIN {T}.REGION r ON n.N_REGIONKEY = r.R_REGIONKEY"
)
ORDERS_TO_CUSTOMER = f"{T}.ORDERS o JOIN {T}.CUSTOMER c ON o.O_CUSTKEY = c.C_CUSTKEY"


def wrap(inner: str) -> str:
    """The connector's outer wrapper (GetRows)."""
    return f'SELECT * FROM ({inner}) AS "_"'


def normalise(rows):
    """Rows as tuples of comparable values (Decimal and float compare to 2 places)."""
    def value(v):
        if isinstance(v, (Decimal, float)):
            return round(Decimal(str(v)), 2)
        return v
    return sorted(tuple(value(v) for v in row) for row in rows)


class SemanticViewOracleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.conn = snowflake.connector.connect(connection_name=CONNECTION_NAME, server_session_keep_alive=False)

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def rows(self, sql: str):
        cur = self.conn.cursor()
        try:
            cur.execute(sql)
            return cur.fetchall()
        finally:
            cur.close()

    def assertSameRows(self, connector_sql: str, oracle_sql: str):
        self.assertEqual(normalise(self.rows(connector_sql)), normalise(self.rows(oracle_sql)))

    # --- Named filters (F1): bare boolean column folds to = TRUE -------------------------

    def test_named_filter(self):
        self.assertSameRows(
            wrap(f'SELECT "REGION_NAME" AS "REGION_NAME", AGG("ORDER_COUNT") AS "Orders" '
                 f'FROM {SVS}.SV_V2_ORDERS WHERE "URGENT_ONLY" = TRUE GROUP BY 1'),
            f"SELECT r.R_NAME, COUNT(*) FROM {ORDERS_TO_REGION} WHERE o.O_ORDERPRIORITY = '1-URGENT' GROUP BY 1",
        )

    def test_named_filter_slicer_values(self):
        """A slicer lists a fact-level filter's values: the connector groups it (plain SELECT is 000603)."""
        self.assertSameRows(
            wrap(f'SELECT "URGENT_ONLY" AS "URGENT_ONLY" FROM {SVS}.SV_V2_ORDERS GROUP BY 1'),
            f"SELECT DISTINCT o.O_ORDERPRIORITY = '1-URGENT' FROM {ORDERS_TO_REGION}",
        )

    def test_named_filter_negated_plus_dimension_filter(self):
        self.assertSameRows(
            wrap(f'SELECT AGG("ORDER_COUNT") AS "Orders" FROM {SVS}.SV_V2_ORDERS '
                 f'WHERE "HIGH_VALUE" <> TRUE AND "IS_OPEN" = TRUE AND "REGION_NAME" = \'EUROPE\''),
            f"SELECT COUNT(*) FROM {ORDERS_TO_REGION} "
            f"WHERE NOT (o.O_TOTALPRICE > 300000) AND o.O_ORDERSTATUS = 'O' AND r.R_NAME = 'EUROPE'",
        )

    # --- Aggregates over dimensions and facts (1c) ---------------------------------------

    def test_aggregates_over_fact(self):
        self.assertSameRows(
            wrap(f'SELECT "REGION_NAME" AS "REGION_NAME", SUM("ORDER_PRICE") AS "s", AVG("ORDER_PRICE") AS "a", '
                 f'MIN("ORDER_PRICE") AS "mn", MAX("ORDER_PRICE") AS "mx", COUNT(DISTINCT "ORDER_STATUS") AS "d" '
                 f'FROM {SVS}.SV_V2_ORDERS GROUP BY 1'),
            f"SELECT r.R_NAME, SUM(o.O_TOTALPRICE), AVG(o.O_TOTALPRICE), MIN(o.O_TOTALPRICE), MAX(o.O_TOTALPRICE), "
            f"COUNT(DISTINCT o.O_ORDERSTATUS) FROM {ORDERS_TO_REGION} GROUP BY 1",
        )

    def test_aggregate_alias_filter_goes_outside(self):
        """[Revenue] > x after grouping: the filter must apply after aggregation."""
        self.assertSameRows(
            f'SELECT * FROM (SELECT "MARKET_SEGMENT" AS "MARKET_SEGMENT", AGG("TOTAL_REVENUE") AS "Revenue" '
            f'FROM {SVS}.SV_V2_ORDERS GROUP BY 1) AS "_" WHERE "Revenue" > 45500000000',
            f"SELECT c.C_MKTSEGMENT, SUM(o.O_TOTALPRICE) FROM {ORDERS_TO_CUSTOMER} GROUP BY 1 "
            f"HAVING SUM(o.O_TOTALPRICE) > 45500000000",
        )

    # --- LIKE escaping (FormatSqlValue doubles backslashes) ------------------------------

    def test_like_escaped_underscore_is_literal(self):
        """Text.Contains([NATION_NAME], "UNITED_") must not treat _ as a wildcard."""
        escaped = self.rows(
            wrap(f'SELECT "NATION_NAME" AS "NATION_NAME" FROM {SVS}.SV_V2_ORDERS '
                 f'WHERE "NATION_NAME" LIKE \'%UNITED\\\\_%\' ESCAPE \'\\\\\' GROUP BY 1'))
        unescaped = self.rows(
            wrap(f'SELECT "NATION_NAME" AS "NATION_NAME" FROM {SVS}.SV_V2_ORDERS '
                 f'WHERE "NATION_NAME" LIKE \'%UNITED_%\' GROUP BY 1'))
        self.assertEqual(escaped, [])
        self.assertEqual(len(unescaped), 2)  # UNITED KINGDOM, UNITED STATES

    # --- Variables (F2/F3): arguments to the view in the standard SQL FROM clause --------

    def with_variables(self, select: str, view: str, arguments: str, rest: str = " GROUP BY 1") -> str:
        return wrap(f"SELECT {select} FROM {SVS}.{view}({arguments}){rest}")

    def test_variable_number(self):
        self.assertSameRows(
            self.with_variables('"PRICE_TIER" AS "PRICE_TIER", AGG("TOTAL_REVENUE") AS "TOTAL_REVENUE"',
                                "SV_V2_VARIABLES", '"MIN_PRICE" => 300000::NUMBER(38,0)'),
            f"SELECT IFF(o.O_TOTALPRICE >= 300000, 'PREMIUM', 'STANDARD'), SUM(o.O_TOTALPRICE) "
            f"FROM {ORDERS_TO_CUSTOMER} GROUP BY 1",
        )

    def test_variable_date_and_dimension_filter(self):
        self.assertSameRows(
            self.with_variables('"ERA" AS "ERA", AGG("OPEN_AWARE_COUNT") AS "OPEN_AWARE_COUNT"',
                                "SV_V2_VARIABLES", '"CUTOFF_DATE" => \'1996-06-30\'::DATE',
                                ' WHERE "MARKET_SEGMENT" = \'BUILDING\' GROUP BY 1'),
            f"SELECT IFF(o.O_ORDERDATE < '1996-06-30', 'HISTORIC', 'RECENT'), COUNT(*) "
            f"FROM {ORDERS_TO_CUSTOMER} WHERE c.C_MKTSEGMENT = 'BUILDING' GROUP BY 1",
        )

    def test_variable_text_with_quote_escaping(self):
        """A value with a quote and a backslash still binds as one literal (no rows match it)."""
        self.assertSameRows(
            self.with_variables('"IS_FOCUS_SEGMENT" AS "IS_FOCUS_SEGMENT", AGG("OPEN_AWARE_COUNT") AS "OPEN_AWARE_COUNT"',
                                "SV_V2_VARIABLES", '"FOCUS_SEGMENT" => \'O\'\'Brien\\\\x\'::VARCHAR(134217728)'),
            f"SELECT FALSE, COUNT(*) FROM {ORDERS_TO_CUSTOMER}",
        )

    def test_variable_boolean_and_metric_filter(self):
        self.assertSameRows(
            wrap(f'SELECT * FROM (SELECT "MARKET_SEGMENT" AS "MARKET_SEGMENT", AGG("OPEN_AWARE_COUNT") AS "OPEN_AWARE_COUNT" '
                 f'FROM {SVS}.SV_V2_VARIABLES("INCLUDE_OPEN" => FALSE::BOOLEAN) GROUP BY 1) AS "_" '
                 f'WHERE "OPEN_AWARE_COUNT" > 153200'),
            f"SELECT c.C_MKTSEGMENT, COUNT_IF(o.O_ORDERSTATUS <> 'O') FROM {ORDERS_TO_CUSTOMER} GROUP BY 1 "
            f"HAVING COUNT_IF(o.O_ORDERSTATUS <> 'O') > 153200",
        )

    def test_variable_with_fact_next_to_dimension(self):
        """Facts can be selected next to dimensions with variables set (SEMANTIC_VIEW() rejects this, 010935)."""
        self.assertSameRows(
            self.with_variables('"PRICE_TIER" AS "PRICE_TIER", SUM("ORDER_PRICE") AS "ORDER_PRICE"',
                                "SV_V2_VARIABLES", '"MIN_PRICE" => 300000::NUMBER(38,0)'),
            f"SELECT IFF(o.O_TOTALPRICE >= 300000, 'PREMIUM', 'STANDARD'), SUM(o.O_TOTALPRICE) "
            f"FROM {ORDERS_TO_CUSTOMER} GROUP BY 1",
        )

    def test_required_variable(self):
        self.assertSameRows(
            self.with_variables('"ORDER_STATUS" AS "ORDER_STATUS", AGG("YEAR_REVENUE") AS "YEAR_REVENUE"',
                                "SV_V2_REQUIRED_VAR", '"TARGET_YEAR" => 1997::NUMBER(38,0)'),
            f"SELECT O_ORDERSTATUS, SUM(IFF(YEAR(O_ORDERDATE) = 1997, O_TOTALPRICE, 0)) FROM {T}.ORDERS GROUP BY 1",
        )

    def test_countrows_counts_the_null_group(self):
        """COUNTROWS renders as COUNT(IFF(dim IS NULL, 0, 1)), so the NULL group isn't counted as 0."""
        # COALESCE outside the connector's query only so the rows sort; the NULL group stays a group
        self.assertSameRows(
            f'SELECT COALESCE("PRIORITY_OR_NULL", \'(null)\'), "RowCount" FROM ('
            f'SELECT "PRIORITY_OR_NULL" AS "PRIORITY_OR_NULL", COUNT(IFF("PRIORITY_OR_NULL" IS NULL, 0, 1)) AS "RowCount" '
            f'FROM {SVS}.SV_V2_ORDERS GROUP BY 1) AS "_"',
            f"SELECT COALESCE(NULLIF(O_ORDERPRIORITY, '5-LOW'), '(null)'), COUNT(*) FROM {T}.ORDERS GROUP BY 1",
        )

    def test_required_variable_missing_fails(self):
        with self.assertRaises(snowflake.connector.errors.ProgrammingError) as ctx:
            self.rows(wrap(f'SELECT AGG("YEAR_REVENUE") AS "r" FROM {SVS}.SV_V2_REQUIRED_VAR'))
        self.assertIn("010930", str(ctx.exception))

    # --- GA modelling features through the AGG() path ------------------------------------

    def test_semi_additive(self):
        self.assertSameRows(
            wrap(f'SELECT "REGION_NAME" AS "REGION_NAME", AGG("CLOSING_BALANCE") AS "c" '
                 f'FROM {SVS}.SV_V2_SEMI_ADDITIVE GROUP BY 1'),
            f"SELECT REGION_NAME, SUM(BALANCE) FROM {T2}.ACCOUNT_BALANCE "
            f"WHERE SNAPSHOT_DATE = (SELECT MAX(SNAPSHOT_DATE) FROM {T2}.ACCOUNT_BALANCE) GROUP BY 1",
        )

    def test_range_join(self):
        self.assertSameRows(
            wrap(f'SELECT "PERIOD_NAME" AS "PERIOD_NAME", AGG("ORDER_COUNT") AS "n" FROM {SVS}.SV_V2_RANGE '
                 f'WHERE "PERIOD_NAME" LIKE \'FY1995%\' GROUP BY 1'),
            f"SELECT f.PERIOD_NAME, COUNT(*) FROM {T}.ORDERS o JOIN {T2}.FISCAL_PERIOD f "
            f"ON o.O_ORDERDATE >= f.START_DATE AND o.O_ORDERDATE < f.END_DATE "
            f"WHERE f.PERIOD_NAME LIKE 'FY1995%' GROUP BY 1",
        )

    def test_using_relationships(self):
        self.assertSameRows(
            wrap(f'SELECT "YEAR_MONTH" AS "YEAR_MONTH", AGG("SHIPPED_QTY") AS "s", AGG("RECEIVED_QTY") AS "r" '
                 f'FROM {SVS}.SV_V2_USING WHERE "YEAR_MONTH" = \'1995-03\' GROUP BY 1'),
            f"SELECT '1995-03', "
            f"(SELECT SUM(L_QUANTITY) FROM {T}.LINEITEM WHERE TO_CHAR(L_SHIPDATE, 'YYYY-MM') = '1995-03'), "
            f"(SELECT SUM(L_QUANTITY) FROM {T}.LINEITEM WHERE TO_CHAR(L_RECEIPTDATE, 'YYYY-MM') = '1995-03')",
        )

    # --- Preview features ----------------------------------------------------------------

    @unittest.skipIf(SKIP_PREVIEW, "SV_SKIP_PREVIEW=1")
    def test_preview_many_to_many(self):
        self.assertSameRows(
            wrap(f'SELECT "MARKET_SEGMENT" AS "MARKET_SEGMENT", AGG("TARGET_TOTAL") AS "t" '
                 f'FROM {SVS}.SV_V2_MANY_TO_MANY GROUP BY 1'),
            f"SELECT MKTSEGMENT, SUM(TARGET_AMOUNT) FROM {T2}.SEGMENT_TARGET GROUP BY 1",
        )

    @unittest.skipIf(SKIP_PREVIEW, "SV_SKIP_PREVIEW=1")
    def test_preview_lod(self):
        self.assertSameRows(
            wrap(f'SELECT "MARKET_SEGMENT" AS "MARKET_SEGMENT", AGG("AVG_ORDERS_PER_CUSTOMER") AS "a" '
                 f'FROM {SVS}.SV_V2_LOD GROUP BY 1'),
            f"SELECT C_MKTSEGMENT, AVG(n) FROM ("
            f"SELECT c.C_MKTSEGMENT, c.C_CUSTKEY, COUNT(o.O_ORDERKEY) n FROM {T}.CUSTOMER c "
            f"JOIN {T}.ORDERS o ON o.O_CUSTKEY = c.C_CUSTKEY GROUP BY 1, 2) GROUP BY 1",
        )

    @unittest.skipIf(SKIP_PREVIEW, "SV_SKIP_PREVIEW=1")
    def test_preview_imports(self):
        self.assertSameRows(
            wrap(f'SELECT "MARKET_SEGMENT" AS "MARKET_SEGMENT", AGG("TOTAL_REVENUE") AS "r" '
                 f'FROM {SVS}.SV_V2_IMPORTS GROUP BY 1'),
            f"SELECT c.C_MKTSEGMENT, SUM(o.O_TOTALPRICE) FROM {ORDERS_TO_CUSTOMER} GROUP BY 1",
        )

    @unittest.skipIf(SKIP_PREVIEW, "SV_SKIP_PREVIEW=1")
    def test_preview_materialized(self):
        self.assertSameRows(
            wrap(f'SELECT "MARKET_SEGMENT" AS "MARKET_SEGMENT", "ORDER_YEAR" AS "ORDER_YEAR", '
                 f'AGG("TOTAL_REVENUE") AS "r", AGG("ORDER_COUNT") AS "n" '
                 f'FROM {SVS}.SV_V2_MATERIALIZED GROUP BY 1, 2'),
            f"SELECT c.C_MKTSEGMENT, YEAR(o.O_ORDERDATE), SUM(o.O_TOTALPRICE), COUNT(*) "
            f"FROM {ORDERS_TO_CUSTOMER} GROUP BY 1, 2",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
