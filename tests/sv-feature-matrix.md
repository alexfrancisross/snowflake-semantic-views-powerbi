# Semantic view feature matrix (Phase 0 findings)

Observed on the test account (`cs83279`, Snowflake 10.44.101) on 2026-12-15, against the
fixtures in `tpch_sample_data/05_v2_features.sql`. Raw evidence:

- `tests/fixtures/describe/*.json`: `DESCRIBE SEMANTIC VIEW` rows per fixture view
  (`tests/tools/capture_describe.py`)
- `tests/fixtures/phase0_probes.json`: every probe query with its result or error
  (`tests/tools/phase0_probes.py`)

Re-run both scripts after a Snowflake release; a diff in either file means the connector's
assumptions need checking.

## DDL syntax that differs from the docs

| Feature | Docs say | Account accepts |
|---|---|---|
| `MAX_STALENESS` | `MAX_STALENESS = <integer>` | Interval string after `COMMENT`: `MAX_STALENESS = '1 hour'`. DESCRIBE reports `3600 seconds`. |
| Variable comment | `COMMENT '<text>'` | `COMMENT = '<text>'` |
| `VARIABLES` clause | After `RELATIONSHIPS` | Same. Before `RELATIONSHIPS` is a syntax error. |
| Variable references | Bare name | Bare name (`:name` is a syntax error) |
| `SAMPLE_VALUES` | After `COMMENT` | Same. Before `COMMENT` is a syntax error. |
| LOD metric | `AVG(COUNT(x) FIXED DIMENSIONS (...))` | Only as a derived (view-level) metric. Entity-level metrics reject inline LOD (010950). |
| Many-to-many | Reference a non-unique column | The table on the many side also needs a `PRIMARY KEY` or `UNIQUE` key, or metrics on it fail with 010933. |
| Materialization list | n/a | `SHOW MATERIALIZATIONS IN SEMANTIC VIEW <sv>` |

## DESCRIBE row shape

Columns are `object_kind, object_name, parent_entity, property, property_value`.

| object_kind | Properties seen | Notes |
|---|---|---|
| NULL (the view) | `COMMENT`, `EXECUTE_AS`, `MAX_STALENESS` | |
| `TABLE` | `BASE_TABLE_DATABASE_NAME/SCHEMA_NAME/NAME`, `PRIMARY_KEY` (JSON array), `COMMENT`, `SYNONYMS` (JSON array), `SOURCE_IMPORT`, `SOURCE_SEMANTIC_VIEW_DATABASE_NAME/SCHEMA_NAME/NAME` | Imported tables carry the `SOURCE_*` properties |
| `CONSTRAINT` | `CONSTRAINT_TYPE` (`DISTINCT_RANGE`), `START_COLUMN`, `END_COLUMN` | `parent_entity` is the table |
| `RELATIONSHIP` | `TABLE`, `REF_TABLE`, `FOREIGN_KEY` (JSON array), `REF_KEY` | `REF_KEY` is a list of column names (equi or many-to-many), or a list of `{start_column, end_column, type: "RANGE"}` objects (range) |
| `DIMENSION`, `FACT` | `TABLE`, `EXPRESSION`, `DATA_TYPE`, `ACCESS_MODIFIER`, `COMMENT`, `SYNONYMS`, `LABELS` (`["filter"]`), `SAMPLE_VALUES` (JSON array), `IS_ENUM` (`true`), `SOURCE_IMPORT` | A named filter is an ordinary dimension or fact with `LABELS = ["filter"]` |
| `METRIC` | Same as above, plus `NON_ADDITIVE_DIMENSIONS` (JSON objects `{table, dimension, order, null_order}`) and `USING_RELATIONSHIPS` (JSON array) | |
| `DERIVED_METRIC` | `EXPRESSION`, `DATA_TYPE`, `ACCESS_MODIFIER`, `COMMENT` | `parent_entity` is NULL. LOD shows only inside `EXPRESSION`. |
| `VARIABLE` | `DATA_TYPE`, `DEFAULT_VALUE` (a SQL expression, e.g. `'BUILDING'`, `TO_DATE('1995-01-01')`), `COMMENT` | **No `DEFAULT_VALUE` row means the variable is required** |
| `IMPORT` | `IMPORTED_SEMANTIC_VIEW_DATABASE_NAME/SCHEMA_NAME/NAME` | `object_name` is a system id (`SYS_IMPORT_<uuid>`) that members reference through `SOURCE_IMPORT` |

Not in DESCRIBE: **tags** (and `INFORMATION_SCHEMA.TAG_REFERENCES(..., 'SEMANTIC VIEW')` returns
no rows for member-level tags either) and **materializations** (only `MAX_STALENESS` appears).

## SHOW output

- `SHOW SEMANTIC DIMENSIONS/METRICS/FACTS` return `database_name, schema_name, semantic_view_name,
  table_name, name, data_type, synonyms, comment, labels`. That means synonyms and the filter label
  are available without DESCRIBE.
- Derived metrics have an empty `table_name`.
- **Private facts and metrics are not listed**, so the connector never shows them.
- **Imported members are listed with the base view's `semantic_view_name`** (for example
  `SV_V2_ACCOUNT_BASE`), not the importing view's. Their bare names query fine through the importing view.
- `SHOW SEMANTIC DIMENSIONS IN <sv> FOR METRIC <m>` returns `table_name, name, data_type, required,
  synonyms, comment, labels`. The metric name can be qualified (`CUSTOMER.CUSTOMER_COUNT`) or bare.

## Query behaviour

| Question | Answer | Consequence for the connector |
|---|---|---|
| Does a named filter work in standard SQL? | **Yes.** `WHERE "URGENT_ONLY"`, `WHERE ORDERS.URGENT_ONLY`, `= TRUE` and `NOT "URGENT_ONLY"` all work, as do dimension filters such as `IS_OPEN`. | F1 stays on the `AGG()` path. No `SEMANTIC_VIEW()` emitter is needed for filters. |
| Can a filter column be selected or grouped? | **Yes**, it groups as TRUE/FALSE. | No error is needed. The column is just a boolean with a `[Filter]` description. |
| Can `SEMANTIC_VIEW(...)` sit inside the connector's outer wrapper (`SELECT * FROM (...) AS "_" WHERE ... ORDER BY ... LIMIT`) or under an outer `GROUP BY`? | Yes | The native-query passthrough relies on it. |
| FACTS and DIMENSIONS together in `SEMANTIC_VIEW()`? | **No** (010935) | One reason variables use the standard SQL form below. |
| Set variables from standard SQL? | **Yes**, as arguments to the view in the FROM clause: `FROM "DB"."S"."SV"("MIN_PRICE" => 300000::NUMBER(38,0), ...)`, with quoted or bare names. Works with facts next to dimensions, `HAVING`, `ORDER BY AGG()`, `LIMIT` and the outer wrapper (re-verified 2026-12-18). The `VARIABLES` keyword in standard SQL is a syntax error (001003). | F3 passes variables as FROM-clause arguments on the `AGG()` path; the `SEMANTIC_VIEW()` emitter was removed. |
| Variable values: types and escaping | `NUMBER`, `'...'::DATE` and `DATE '...'`, `'O''Brien'`, `TRUE/FALSE` and `NULL` all work. Variables also work inside `WHERE`. | Inline escaped literals through `FormatSqlValue` |
| Missing required variable | **010930** `No value provided for variable 'X', and no default value is defined.` in both forms. An unknown or wrong-case name is 010928 and a wrong type 010916, also identical in both forms. | Check before execution in the connector and raise a clear error. If the error does reach Snowflake, map 010930. |
| Dimension-only query on a view with a required variable | Works (the variable is only referenced by a metric) | Navigation and the preview's dimension probe don't fail |
| Grain or "not related" errors | **None found**, even for a coarse metric split by a finer dimension (ORDERS.ORDER_COUNT by LINEITEM.SHIP_MODE returns per-ship-mode order counts). For every metric in `SV_LINEITEM_DETAIL`, `SV_SUPPLY_CHAIN`, `SV_CUSTOMER_ORDERS`, `SV_V2_ORDERS` and `SV_V2_LOD`, `FOR METRIC` lists every dimension, and `CUSTOMER_COUNT` by `ORDER_STATUS` (a many-side dimension) returns rows. | 1c is still worth doing for views that do raise it, but it is rarer than assumed. Keep the explanation generic and key it on `FOR METRIC`. |
| README "preview errors on complex views" | **No longer reproduce.** The connector-style all-columns query (`dims + facts + AGG(metrics) GROUP BY dims`) succeeds on `SV_SUPPLY_CHAIN` and `SV_LINEITEM_DETAIL`. | Re-check in the Desktop Navigator on the VM, then update the README limitation. |
| `SELECT *` on a view with metrics | 010236 (`... in FACTS clause must be one of the following types: (DIMENSION, FACT)`) | The connector never emits `SELECT *`. Map 010236 to a helpful message in case it appears. |
| IMPORTS through standard SQL and `SEMANTIC_VIEW()` | Both work with bare or entity-qualified member names | No qualification change needed |
| Ad-hoc `WITH x AS SEMANTIC VIEW` | **Syntax error** in every form tried (`001003 unexpected 'SEMANTIC'`) | Not enabled on this account. The capability probe returns unsupported, and F5 is passthrough-only for `SEMANTIC_VIEW(`. |
| LOD, semi-additive, range, `USING`, many-to-many, derived metrics, materialized view through standard SQL | All work, and the results match hand checks (for example closing balance EUROPE 2300 = 1500 + 800; M:M targets AUTOMOBILE 150 = 100 + 50) | Regression tests only |
| Private fact queried by name | 000904 invalid identifier | It never appears in SHOW, so this can't come from the connector |
| Row-count shape `COUNT("dim")` on a filter view | Works, but returns 0 for the group where `dim` is NULL | COUNTROWS renders as `COUNT(IFF("dim" IS NULL, 0, 1))` (`SV_V2_ORDERS.PRIORITY_OR_NULL`: 0 before, 300589 after, equal to `ORDER_COUNT`) |
| Plain aggregates on dimensions and facts (`MIN/MAX/SUM/AVG/COUNT/COUNT(DISTINCT)` next to `AGG(metric)`) | Work in standard SQL | OnGroup emits them instead of substituting a metric by position (the old fallback returned wrong totals) |
| Aggregates M can't express (e.g. `List.Product`) | Power Query never calls `OnGroup`; it evaluates locally over the all-columns query | Not interceptable by the connector; in DirectQuery the visual fails to fold. Documented limitation. |

## Preview availability on the test account

| Feature | Status here |
|---|---|
| LOD (`FIXED DIMENSIONS`) | Enabled |
| Composable `IMPORTS` | Enabled |
| User-defined materialization (`ADD MATERIALIZATION`) | Enabled (state `ACTIVE`, refresh mode `FULL`) |
| Range joins, `USING` | Enabled (open preview) |
| Direct many-to-many | Enabled (public preview) |
| Ad-hoc `WITH ... AS SEMANTIC VIEW` | **Not enabled** |

## Answered on the VM (PQTest 2.160.2)

- `ExecuteMetadataQuery` (ADBC) returns `DESCRIBE SEMANTIC VIEW` rows unchanged, with lowercase
  column names (`tests/pqtest/queries/02-metadata/SV-V2-Describe-Schema`).

- `SHOW SEMANTIC VARIABLES IN SCHEMA` lists variables alphabetically with `data_type` and
  `default_value` (NULL = required). The `(parameters)` function's arguments follow this order.
- Variables mode (FROM-clause arguments, `"SV"("V" => value::TYPE)`; before 2026-12-18
  `SEMANTIC_VIEW(... VARIABLES ...)`) returns the oracle values for NUMBER, DATE, VARCHAR, BOOLEAN and a required variable
  (`03-data/SV-V2-Variables-*`, `SV-V2-RequiredVariable`, `tests/integration/test_oracle.py`).
- With no variable values the `(parameters)` item returns exactly what the plain item does.
- A filter on a `Table.Group` output column (`[Revenue] > 0`) used to fail in both paths
  (000990 / 000904 from the inner `WHERE`). Fixed: such filters go after aggregation.
- Ad-hoc `WITH ... AS SEMANTIC VIEW` through `SnowflakeSemanticViews.Query` still fails with a
  syntax error on this account (`06-preview/Preview-AdHocSemanticView`).
- `'a\%b' LIKE ... ESCAPE '\\'`: Snowflake string literals treat backslash as an escape, so the
  connector's LIKE escaping only works when `FormatSqlValue` doubles backslashes (fixed in 3.4.0).

## Answered on the VM (Power BI Desktop 2.160, 2026-12-18)

- Does Desktop show `Documentation.FieldDescription` from a custom connector's DirectQuery table
  type in the Fields pane? **No.** `SV_V2_ORDERS` loaded through Get Data has no column
  descriptions in the model (`INFO.VIEW.COLUMNS()`), while the same table from the generated
  TMDL has all of them. Descriptions reach the Fields pane through the PBIT generator only.
- Does a navigation item whose `Data` is a function work with an M parameter in DirectQuery?
  **Yes**: the fixture's `SV_V2_VARIABLES_PARAM` passes the `MinPrice` parameter and gives the
  oracle's totals (DAX query 22). Bound to a Decimal number column, a report filter at 450000
  sends `MIN_PRICE => 450000` (checklist item 6). DAX queries from external tools don't set a
  bound parameter, so pbisv can only test the parameter's default.
- Does the Navigator preview still error on `SV_SUPPLY_CHAIN` / `SV_LINEITEM_DETAIL`? **No**
  (checklist item 3). The `SV_V2_ORDERS` preview failed with an internal error (000603) until the
  preview probe stopped selecting named filters without `GROUP BY` (8c25e3d).
