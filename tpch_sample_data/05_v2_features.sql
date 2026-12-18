/*
 * Script: 05_v2_features.sql
 * Purpose: Semantic views that exercise the newer semantic view features (v3.4.0 test fixtures)
 *
 * Creates:
 *   - TPCH_RICH_TABLES_V2: small deterministic helper tables (date dimension, fiscal periods,
 *     account balance snapshots, segment targets)
 *   - TPCH_RICH_SVS_V2: one semantic view per feature group
 *       SV_V2_ORDERS         synonyms and comments at every level, named filters (fact and
 *                            dimension), sample values with IS_ENUM, tags, PRIVATE fact,
 *                            derived metric
 *       SV_V2_VARIABLES      variables with defaults (NUMBER, VARCHAR, DATE, BOOLEAN)
 *       SV_V2_REQUIRED_VAR   a variable with no default
 *       SV_V2_RANGE          range join (orders to fiscal periods)
 *       SV_V2_USING          two relationships to one dimension, metrics pick one with USING
 *       SV_V2_SEMI_ADDITIVE  NON ADDITIVE BY metric over balance snapshots
 *       SV_V2_MANY_TO_MANY   direct many-to-many relationship (non-unique key)
 *       SV_V2_LOD            level of detail metric (preview)
 *       SV_V2_ACCOUNT_BASE / SV_V2_IMPORTS   composable semantics (preview)
 *       SV_V2_MATERIALIZED   MAX_STALENESS plus a user-defined materialization (preview)
 *
 * Prerequisites:
 *   - 01_tpch_rich_tables.sql has been run (TPCH_RICH_DB.TPCH_RICH_TABLES)
 *
 * Execution:
 *   snow sql -f 05_v2_features.sql
 *
 * Preview statements are marked "-- PREVIEW". If the account doesn't have the preview,
 * the statement fails and the rest of the script still runs when executed statement by
 * statement (tests/tools/run_fixture_sql.py does this).
 *
 * Teardown: 99_teardown_v2.sql
 */

-- ============================================================================
-- SETUP
-- ============================================================================
USE DATABASE TPCH_RICH_DB;
CREATE SCHEMA IF NOT EXISTS TPCH_RICH_TABLES_V2;
CREATE SCHEMA IF NOT EXISTS TPCH_RICH_SVS_V2;

-- ============================================================================
-- HELPER TABLES
-- ============================================================================
CREATE OR REPLACE TABLE TPCH_RICH_TABLES_V2.DATE_DIM AS
SELECT
    DATEADD(DAY, SEQ4(), '1992-01-01'::DATE) AS D_DATE,
    YEAR(D_DATE) AS D_YEAR,
    MONTH(D_DATE) AS D_MONTH,
    TO_CHAR(D_DATE, 'YYYY-MM') AS D_YEAR_MONTH
FROM TABLE(GENERATOR(ROWCOUNT => 2557));

COMMENT ON TABLE TPCH_RICH_TABLES_V2.DATE_DIM IS 'Calendar dates 1992-01-01 to 1998-12-31';

CREATE OR REPLACE TABLE TPCH_RICH_TABLES_V2.FISCAL_PERIOD AS
SELECT
    'FY' || YEAR(START_DATE) || '-Q' || QUARTER(START_DATE) AS PERIOD_NAME,
    START_DATE,
    DATEADD(QUARTER, 1, START_DATE) AS END_DATE
FROM (
    SELECT DATEADD(QUARTER, SEQ4(), '1992-01-01'::DATE) AS START_DATE
    FROM TABLE(GENERATOR(ROWCOUNT => 28))
);

COMMENT ON TABLE TPCH_RICH_TABLES_V2.FISCAL_PERIOD IS 'Fiscal quarters as half-open date ranges';

CREATE OR REPLACE TABLE TPCH_RICH_TABLES_V2.ACCOUNT_BALANCE (
    ACCOUNT_ID NUMBER,
    REGION_NAME VARCHAR,
    SNAPSHOT_DATE DATE,
    BALANCE NUMBER(12, 2)
);

INSERT INTO TPCH_RICH_TABLES_V2.ACCOUNT_BALANCE VALUES
    (1, 'EUROPE',  '1998-01-31', 1000), (1, 'EUROPE',  '1998-02-28', 1200), (1, 'EUROPE',  '1998-03-31', 1500),
    (2, 'EUROPE',  '1998-01-31',  500), (2, 'EUROPE',  '1998-02-28',  600), (2, 'EUROPE',  '1998-03-31',  800),
    (3, 'AMERICA', '1998-01-31', 2000), (3, 'AMERICA', '1998-02-28', 1800), (3, 'AMERICA', '1998-03-31', 1700);

COMMENT ON TABLE TPCH_RICH_TABLES_V2.ACCOUNT_BALANCE IS 'Month-end account balance snapshots (semi-additive)';

CREATE OR REPLACE TABLE TPCH_RICH_TABLES_V2.SEGMENT_TARGET (
    MKTSEGMENT VARCHAR,
    TARGET_NAME VARCHAR,
    TARGET_AMOUNT NUMBER(12, 2)
);

INSERT INTO TPCH_RICH_TABLES_V2.SEGMENT_TARGET VALUES
    ('AUTOMOBILE', 'Growth', 100), ('AUTOMOBILE', 'Retention', 50),
    ('BUILDING',   'Growth', 200),
    ('FURNITURE',  'Growth', 300), ('FURNITURE',  'Retention', 75), ('FURNITURE', 'Stretch', 25),
    ('HOUSEHOLD',  'Growth', 400),
    ('MACHINERY',  'Growth', 500), ('MACHINERY',  'Retention', 10);

COMMENT ON TABLE TPCH_RICH_TABLES_V2.SEGMENT_TARGET IS 'Sales targets per market segment; several rows per segment (many-to-many)';

CREATE TAG IF NOT EXISTS TPCH_RICH_SVS_V2.METRIC_OWNER ALLOWED_VALUES 'finance', 'sales', 'ops';
CREATE TAG IF NOT EXISTS TPCH_RICH_SVS_V2.METRIC_STATUS ALLOWED_VALUES 'certified', 'draft';

-- ============================================================================
-- SEMANTIC VIEW: SV_V2_ORDERS
-- Synonyms, comments, named filters, sample values, tags, PRIVATE, derived metric
-- ============================================================================
CREATE OR REPLACE SEMANTIC VIEW TPCH_RICH_SVS_V2.SV_V2_ORDERS
TABLES (
    ORDERS AS TPCH_RICH_DB.TPCH_RICH_TABLES.ORDERS PRIMARY KEY (O_ORDERKEY)
        WITH SYNONYMS ('sales orders', 'purchases') COMMENT = 'Order headers',
    CUSTOMER AS TPCH_RICH_DB.TPCH_RICH_TABLES.CUSTOMER PRIMARY KEY (C_CUSTKEY)
        WITH SYNONYMS ('clients') COMMENT = 'Customer master data',
    NATION AS TPCH_RICH_DB.TPCH_RICH_TABLES.NATION PRIMARY KEY (N_NATIONKEY) COMMENT = 'Nations',
    REGION AS TPCH_RICH_DB.TPCH_RICH_TABLES.REGION PRIMARY KEY (R_REGIONKEY) COMMENT = 'Regions'
)
RELATIONSHIPS (
    ORDER_CUSTOMER AS ORDERS(O_CUSTKEY) REFERENCES CUSTOMER(C_CUSTKEY),
    CUSTOMER_NATION AS CUSTOMER(C_NATIONKEY) REFERENCES NATION(N_NATIONKEY),
    NATION_REGION AS NATION(N_REGIONKEY) REFERENCES REGION(R_REGIONKEY)
)
FACTS (
    ORDERS.ORDER_PRICE AS O_TOTALPRICE WITH SYNONYMS ('order value') COMMENT = 'Order total price',
    PRIVATE ORDERS.ORDER_KEY_FACT AS O_ORDERKEY COMMENT = 'Private: order key used by metrics',
    ORDERS.URGENT_ONLY LABELS = (FILTER) AS O_ORDERPRIORITY = '1-URGENT'
        COMMENT = 'Only urgent orders',
    ORDERS.HIGH_VALUE LABELS = (FILTER) AS O_TOTALPRICE > 300000
        COMMENT = 'Orders over 300,000'
)
DIMENSIONS (
    ORDERS.ORDER_STATUS AS O_ORDERSTATUS
        WITH SYNONYMS ('status', 'fulfilment state') COMMENT = 'Order status: F=Fulfilled, O=Open, P=Pending',
    ORDERS.ORDER_PRIORITY AS O_ORDERPRIORITY COMMENT = 'Order priority (1-URGENT to 5-LOW)',
    ORDERS.PRIORITY_OR_NULL AS NULLIF(O_ORDERPRIORITY, '5-LOW')
        COMMENT = 'Order priority, NULL for 5-LOW (a dimension with a NULL group)',
    ORDERS.ORDER_YEAR AS YEAR(O_ORDERDATE) COMMENT = 'Year the order was placed',
    ORDERS.IS_OPEN LABELS = (FILTER) AS O_ORDERSTATUS = 'O' COMMENT = 'Only open orders',
    CUSTOMER.MARKET_SEGMENT AS C_MKTSEGMENT
        WITH SYNONYMS ('segment') COMMENT = 'Market segment',
    NATION.NATION_NAME AS N_NAME WITH SYNONYMS ('country') COMMENT = 'Nation name',
    REGION.REGION_NAME AS R_NAME WITH SYNONYMS ('geo', 'territory') COMMENT = 'Region name'
)
METRICS (
    ORDERS.TOTAL_REVENUE AS SUM(O_TOTALPRICE)
        WITH SYNONYMS ('sales', 'revenue')
        WITH TAG (TPCH_RICH_SVS_V2.METRIC_OWNER = 'finance', TPCH_RICH_SVS_V2.METRIC_STATUS = 'certified')
        COMMENT = 'Total order value in dollars',
    ORDERS.ORDER_COUNT AS COUNT(ORDERS.ORDER_KEY_FACT) WITH SYNONYMS ('number of orders') COMMENT = 'Number of orders',
    CUSTOMER.CUSTOMER_COUNT AS COUNT(C_CUSTKEY) COMMENT = 'Number of customers',
    REVENUE_PER_CUSTOMER AS ORDERS.TOTAL_REVENUE / NULLIF(CUSTOMER.CUSTOMER_COUNT, 0)
        COMMENT = 'Derived: revenue divided by customer count'
)
COMMENT = 'v3.4.0 fixture: synonyms, comments, named filters, sample values, tags, private fact, derived metric';

-- Sample values (GA). Kept as a separate statement so the view above still exists if the
-- clause is rejected; Phase 0 records which form the account accepts.
CREATE OR REPLACE SEMANTIC VIEW TPCH_RICH_SVS_V2.SV_V2_SAMPLE_VALUES
TABLES (
    ORDERS AS TPCH_RICH_DB.TPCH_RICH_TABLES.ORDERS PRIMARY KEY (O_ORDERKEY),
    CUSTOMER AS TPCH_RICH_DB.TPCH_RICH_TABLES.CUSTOMER PRIMARY KEY (C_CUSTKEY)
)
RELATIONSHIPS (
    ORDER_CUSTOMER AS ORDERS(O_CUSTKEY) REFERENCES CUSTOMER(C_CUSTKEY)
)
DIMENSIONS (
    ORDERS.ORDER_STATUS AS O_ORDERSTATUS COMMENT = 'Order status (enumerated)'
        SAMPLE_VALUES ('F', 'O', 'P') IS_ENUM,
    CUSTOMER.MARKET_SEGMENT AS C_MKTSEGMENT COMMENT = 'Market segment (examples only)'
        SAMPLE_VALUES ('AUTOMOBILE', 'BUILDING', 'FURNITURE')
)
METRICS (
    ORDERS.TOTAL_REVENUE AS SUM(O_TOTALPRICE) COMMENT = 'Total order value'
)
COMMENT = 'v3.4.0 fixture: SAMPLE_VALUES with and without IS_ENUM';

-- ============================================================================
-- SEMANTIC VIEW: SV_V2_VARIABLES
-- Variables with defaults, one per type, and a fact to select next to dimensions
-- ============================================================================
CREATE OR REPLACE SEMANTIC VIEW TPCH_RICH_SVS_V2.SV_V2_VARIABLES
TABLES (
    ORDERS AS TPCH_RICH_DB.TPCH_RICH_TABLES.ORDERS PRIMARY KEY (O_ORDERKEY),
    CUSTOMER AS TPCH_RICH_DB.TPCH_RICH_TABLES.CUSTOMER PRIMARY KEY (C_CUSTKEY)
)
RELATIONSHIPS (
    ORDER_CUSTOMER AS ORDERS(O_CUSTKEY) REFERENCES CUSTOMER(C_CUSTKEY)
)
VARIABLES (
    MIN_PRICE NUMBER DEFAULT 0 COMMENT = 'Orders below this price are tiered STANDARD',
    FOCUS_SEGMENT VARCHAR DEFAULT 'BUILDING' COMMENT = 'Segment flagged as focus',
    CUTOFF_DATE DATE DEFAULT TO_DATE('1995-01-01') COMMENT = 'Orders before this date are HISTORIC',
    INCLUDE_OPEN BOOLEAN DEFAULT TRUE COMMENT = 'Count open orders in OPEN_AWARE_COUNT'
)
FACTS (
    ORDERS.ORDER_PRICE AS O_TOTALPRICE COMMENT = 'Order total price'
)
DIMENSIONS (
    ORDERS.PRICE_TIER AS CASE WHEN O_TOTALPRICE >= MIN_PRICE THEN 'PREMIUM' ELSE 'STANDARD' END
        COMMENT = 'PREMIUM when the order price is at least MIN_PRICE',
    ORDERS.ERA AS CASE WHEN O_ORDERDATE < CUTOFF_DATE THEN 'HISTORIC' ELSE 'RECENT' END
        COMMENT = 'HISTORIC before CUTOFF_DATE',
    CUSTOMER.IS_FOCUS_SEGMENT AS C_MKTSEGMENT = FOCUS_SEGMENT
        COMMENT = 'TRUE for the FOCUS_SEGMENT customers',
    CUSTOMER.MARKET_SEGMENT AS C_MKTSEGMENT COMMENT = 'Market segment'
)
METRICS (
    ORDERS.TOTAL_REVENUE AS SUM(O_TOTALPRICE) COMMENT = 'Total order value',
    ORDERS.OPEN_AWARE_COUNT AS COUNT_IF(INCLUDE_OPEN OR O_ORDERSTATUS <> 'O')
        COMMENT = 'Order count; excludes open orders when INCLUDE_OPEN is FALSE'
)
COMMENT = 'v3.4.0 fixture: variables with defaults';

-- ============================================================================
-- SEMANTIC VIEW: SV_V2_REQUIRED_VAR
-- A variable with no default: every query must set it
-- ============================================================================
CREATE OR REPLACE SEMANTIC VIEW TPCH_RICH_SVS_V2.SV_V2_REQUIRED_VAR
TABLES (
    ORDERS AS TPCH_RICH_DB.TPCH_RICH_TABLES.ORDERS PRIMARY KEY (O_ORDERKEY)
)
VARIABLES (
    TARGET_YEAR NUMBER COMMENT = 'Required: the order year to report on'
)
DIMENSIONS (
    ORDERS.ORDER_STATUS AS O_ORDERSTATUS COMMENT = 'Order status'
)
METRICS (
    ORDERS.YEAR_REVENUE AS SUM(IFF(YEAR(O_ORDERDATE) = TARGET_YEAR, O_TOTALPRICE, 0))
        COMMENT = 'Revenue for TARGET_YEAR'
)
COMMENT = 'v3.4.0 fixture: required variable';

-- ============================================================================
-- SEMANTIC VIEW: SV_V2_RANGE
-- Range join: each order maps to the fiscal quarter containing its date
-- ============================================================================
CREATE OR REPLACE SEMANTIC VIEW TPCH_RICH_SVS_V2.SV_V2_RANGE
TABLES (
    ORDERS AS TPCH_RICH_DB.TPCH_RICH_TABLES.ORDERS PRIMARY KEY (O_ORDERKEY),
    FISCAL_PERIOD AS TPCH_RICH_DB.TPCH_RICH_TABLES_V2.FISCAL_PERIOD
        CONSTRAINT FISCAL_RANGE DISTINCT RANGE BETWEEN START_DATE AND END_DATE EXCLUSIVE
)
RELATIONSHIPS (
    ORDER_PERIOD AS ORDERS(O_ORDERDATE) REFERENCES FISCAL_PERIOD(BETWEEN START_DATE AND END_DATE EXCLUSIVE)
)
DIMENSIONS (
    FISCAL_PERIOD.PERIOD_NAME AS PERIOD_NAME COMMENT = 'Fiscal quarter, e.g. FY1995-Q2'
)
METRICS (
    ORDERS.TOTAL_REVENUE AS SUM(O_TOTALPRICE) COMMENT = 'Total order value',
    ORDERS.ORDER_COUNT AS COUNT(O_ORDERKEY) COMMENT = 'Number of orders'
)
COMMENT = 'v3.4.0 fixture: range join';

-- ============================================================================
-- SEMANTIC VIEW: SV_V2_USING
-- Two relationships from line items to the date dimension; metrics choose one
-- ============================================================================
CREATE OR REPLACE SEMANTIC VIEW TPCH_RICH_SVS_V2.SV_V2_USING
TABLES (
    LINEITEM AS TPCH_RICH_DB.TPCH_RICH_TABLES.LINEITEM PRIMARY KEY (L_ORDERKEY, L_LINENUMBER),
    DATES AS TPCH_RICH_DB.TPCH_RICH_TABLES_V2.DATE_DIM PRIMARY KEY (D_DATE)
)
RELATIONSHIPS (
    SHIPPED_ON AS LINEITEM(L_SHIPDATE) REFERENCES DATES(D_DATE),
    RECEIVED_ON AS LINEITEM(L_RECEIPTDATE) REFERENCES DATES(D_DATE)
)
DIMENSIONS (
    DATES.YEAR_MONTH AS D_YEAR_MONTH COMMENT = 'Calendar month'
)
METRICS (
    LINEITEM.SHIPPED_QTY USING (SHIPPED_ON) AS SUM(L_QUANTITY) COMMENT = 'Quantity by ship month',
    LINEITEM.RECEIVED_QTY USING (RECEIVED_ON) AS SUM(L_QUANTITY) COMMENT = 'Quantity by receipt month'
)
COMMENT = 'v3.4.0 fixture: USING multi-path metrics';

-- ============================================================================
-- SEMANTIC VIEW: SV_V2_SEMI_ADDITIVE
-- ============================================================================
CREATE OR REPLACE SEMANTIC VIEW TPCH_RICH_SVS_V2.SV_V2_SEMI_ADDITIVE
TABLES (
    BALANCES AS TPCH_RICH_DB.TPCH_RICH_TABLES_V2.ACCOUNT_BALANCE
)
DIMENSIONS (
    BALANCES.ACCOUNT_ID_DIM AS ACCOUNT_ID COMMENT = 'Account',
    BALANCES.REGION_NAME AS REGION_NAME COMMENT = 'Region',
    BALANCES.SNAPSHOT_MONTH AS SNAPSHOT_DATE COMMENT = 'Snapshot date'
)
METRICS (
    BALANCES.CLOSING_BALANCE NON ADDITIVE BY (BALANCES.SNAPSHOT_MONTH) AS SUM(BALANCE)
        COMMENT = 'Latest snapshot balance (not summed over time)',
    BALANCES.SUMMED_BALANCE AS SUM(BALANCE) COMMENT = 'Naive sum over all snapshots'
)
COMMENT = 'v3.4.0 fixture: semi-additive metric';

-- ============================================================================
-- SEMANTIC VIEW: SV_V2_MANY_TO_MANY
-- CUSTOMER(C_MKTSEGMENT) references a non-unique column: direct many-to-many
-- ============================================================================
CREATE OR REPLACE SEMANTIC VIEW TPCH_RICH_SVS_V2.SV_V2_MANY_TO_MANY
TABLES (
    CUSTOMER AS TPCH_RICH_DB.TPCH_RICH_TABLES.CUSTOMER PRIMARY KEY (C_CUSTKEY),
    -- The unique key is required for metrics on the many-to-many side (error 010933 without it);
    -- the relationship below still joins on the non-unique MKTSEGMENT.
    TARGETS AS TPCH_RICH_DB.TPCH_RICH_TABLES_V2.SEGMENT_TARGET UNIQUE (MKTSEGMENT, TARGET_NAME)
)
RELATIONSHIPS (
    CUSTOMER_TARGETS AS CUSTOMER(C_MKTSEGMENT) REFERENCES TARGETS(MKTSEGMENT)
)
DIMENSIONS (
    CUSTOMER.MARKET_SEGMENT AS C_MKTSEGMENT COMMENT = 'Market segment',
    TARGETS.TARGET_NAME AS TARGET_NAME COMMENT = 'Target name'
)
METRICS (
    CUSTOMER.CUSTOMER_COUNT AS COUNT(C_CUSTKEY) COMMENT = 'Number of customers',
    TARGETS.TARGET_TOTAL AS SUM(TARGET_AMOUNT) COMMENT = 'Sum of targets'
)
COMMENT = 'v3.4.0 fixture: many-to-many relationship';

-- ============================================================================
-- SEMANTIC VIEW: SV_V2_LOD (PREVIEW)
-- ============================================================================
CREATE OR REPLACE SEMANTIC VIEW TPCH_RICH_SVS_V2.SV_V2_LOD
TABLES (
    ORDERS AS TPCH_RICH_DB.TPCH_RICH_TABLES.ORDERS PRIMARY KEY (O_ORDERKEY),
    CUSTOMER AS TPCH_RICH_DB.TPCH_RICH_TABLES.CUSTOMER PRIMARY KEY (C_CUSTKEY)
)
RELATIONSHIPS (
    ORDER_CUSTOMER AS ORDERS(O_CUSTKEY) REFERENCES CUSTOMER(C_CUSTKEY)
)
FACTS (
    ORDERS.ORDER_KEY AS O_ORDERKEY COMMENT = 'Order key'
)
DIMENSIONS (
    CUSTOMER.CUSTOMER_KEY AS C_CUSTKEY COMMENT = 'Customer key',
    CUSTOMER.MARKET_SEGMENT AS C_MKTSEGMENT COMMENT = 'Market segment'
)
METRICS (
    AVG_ORDERS_PER_CUSTOMER AS AVG(COUNT(ORDERS.ORDER_KEY) FIXED DIMENSIONS (CUSTOMER.CUSTOMER_KEY))
        COMMENT = 'Derived LOD: orders per customer, averaged at the query grain',
    ORDERS.ORDER_COUNT AS COUNT(O_ORDERKEY) COMMENT = 'Number of orders'
)
COMMENT = 'v3.4.0 fixture: LOD metric (preview)';

-- ============================================================================
-- SEMANTIC VIEWS: SV_V2_ACCOUNT_BASE and SV_V2_IMPORTS (PREVIEW)
-- The base view exposes its primary key as a fact; the domain view imports it
-- ============================================================================
CREATE OR REPLACE SEMANTIC VIEW TPCH_RICH_SVS_V2.SV_V2_ACCOUNT_BASE
TABLES (
    CUSTOMER AS TPCH_RICH_DB.TPCH_RICH_TABLES.CUSTOMER PRIMARY KEY (C_CUSTKEY)
)
FACTS (
    CUSTOMER.CUSTOMER_KEY AS C_CUSTKEY COMMENT = 'Customer key (exposed for importing views)'
)
DIMENSIONS (
    CUSTOMER.MARKET_SEGMENT AS C_MKTSEGMENT COMMENT = 'Market segment'
)
METRICS (
    CUSTOMER.CUSTOMER_COUNT AS COUNT(C_CUSTKEY) COMMENT = 'Number of customers'
)
COMMENT = 'v3.4.0 fixture: base view for IMPORTS';

-- PREVIEW
CREATE OR REPLACE SEMANTIC VIEW TPCH_RICH_SVS_V2.SV_V2_IMPORTS
IMPORTS (TPCH_RICH_DB.TPCH_RICH_SVS_V2.SV_V2_ACCOUNT_BASE)
TABLES (
    ORDERS AS TPCH_RICH_DB.TPCH_RICH_TABLES.ORDERS PRIMARY KEY (O_ORDERKEY)
)
RELATIONSHIPS (
    ORDER_CUSTOMER AS ORDERS(O_CUSTKEY) REFERENCES CUSTOMER(CUSTOMER_KEY)
)
DIMENSIONS (
    ORDERS.ORDER_STATUS AS O_ORDERSTATUS COMMENT = 'Order status'
)
METRICS (
    ORDERS.TOTAL_REVENUE AS SUM(O_TOTALPRICE) COMMENT = 'Total order value'
)
COMMENT = 'v3.4.0 fixture: composable semantics (preview)';

-- ============================================================================
-- SEMANTIC VIEW: SV_V2_MATERIALIZED (PREVIEW for the user-defined materialization)
-- ============================================================================
CREATE OR REPLACE SEMANTIC VIEW TPCH_RICH_SVS_V2.SV_V2_MATERIALIZED
TABLES (
    ORDERS AS TPCH_RICH_DB.TPCH_RICH_TABLES.ORDERS PRIMARY KEY (O_ORDERKEY),
    CUSTOMER AS TPCH_RICH_DB.TPCH_RICH_TABLES.CUSTOMER PRIMARY KEY (C_CUSTKEY)
)
RELATIONSHIPS (
    ORDER_CUSTOMER AS ORDERS(O_CUSTKEY) REFERENCES CUSTOMER(C_CUSTKEY)
)
DIMENSIONS (
    CUSTOMER.MARKET_SEGMENT AS C_MKTSEGMENT COMMENT = 'Market segment',
    ORDERS.ORDER_YEAR AS YEAR(O_ORDERDATE) COMMENT = 'Order year'
)
METRICS (
    ORDERS.TOTAL_REVENUE AS SUM(O_TOTALPRICE) COMMENT = 'Total order value',
    ORDERS.ORDER_COUNT AS COUNT(O_ORDERKEY) COMMENT = 'Number of orders'
)
COMMENT = 'v3.4.0 fixture: materialization'
MAX_STALENESS = '1 hour';

-- PREVIEW
ALTER SEMANTIC VIEW TPCH_RICH_SVS_V2.SV_V2_MATERIALIZED ADD MATERIALIZATION SEGMENT_YEAR_REVENUE
    WAREHOUSE = XSMALL
    AS DIMENSIONS CUSTOMER.MARKET_SEGMENT, ORDERS.ORDER_YEAR METRICS ORDERS.TOTAL_REVENUE, ORDERS.ORDER_COUNT;
