# Changelog

All notable changes to the Snowflake Semantic Views Power BI Connector.

## [3.4.0] - 2026-12-15

### Added

- **Semantic view metadata in Desktop**: the connector runs `DESCRIBE SEMANTIC VIEW`
  next to the `SHOW` queries and attaches each column's comment, logical table,
  synonyms, sample values (`IS_ENUM` marks a complete list), non-additive
  dimensions, `USING` relationships and import source as its field description.
  Desktop 2.160 doesn't copy these into the model when it loads a DirectQuery table,
  so the Fields pane shows them only for models made with the PBIT generator.
  The table gets a summary of logical tables, primary keys, relationships, filters,
  variables and imports. DESCRIBE only enriches; if it fails, navigation and queries
  work as before. New optional `describeMetadata` argument (default `true`) turns it off.
- **Named filters** (`LABELS = (FILTER)`): a filter is a boolean column. Filtering on
  it (a bare `[URGENT_ONLY]` from a slicer, `= true`, or `not`) folds to
  `WHERE "URGENT_ONLY" = TRUE`.
- **Semantic view variables**: a view with `VARIABLES` gets a second navigator item,
  `<view> (parameters)`, a function with one optional typed parameter per variable,
  usable from a dynamic M parameter. The values are passed as arguments to the view in
  the standard SQL FROM clause (`FROM "DB"."S"."SV"("V" => value::TYPE)`), so the item
  supports facts, row counts, distinct counts and computed columns like the plain item.
  A required variable with no value fails before the query runs. The plain item's SQL
  is unchanged.
- **`SnowflakeSemanticViews.Query(server, warehouse, query)`**: runs a
  `SELECT ... FROM SEMANTIC_VIEW(...)` or `WITH ... AS SEMANTIC VIEW` statement as
  written (no folding). Other SQL is rejected.
- **Aggregates over dimensions and facts** (`SUM`, `AVG`, `MIN`, `MAX`, `COUNT`,
  `COUNT(DISTINCT)`) fold as plain SQL aggregates next to `AGG(metric)`.
- **Clearer errors**: a missing required variable, grain errors (with the dimensions
  the metric supports, from `SHOW SEMANTIC DIMENSIONS ... FOR METRIC`), a suspended
  warehouse and an expired OAuth token now say what to change.
- **PBIT/TMDL generator**: column and table descriptions from DESCRIBE, display
  folders by logical table, synonyms in the culture's linguistic metadata (Q&A and
  Copilot), and `summarizeBy: none` for `IS_ENUM` dimensions.
- **New connector icon**, also shown in Add/Remove Programs.
- **Tests**: v2 fixture views (`tpch_sample_data/05_v2_features.sql`), DESCRIBE goldens,
  PQTest cases for every feature above (including `06-preview` for IMPORTS, LOD,
  many-to-many, materializations and ad-hoc views), a base-table SQL oracle
  (`tests/integration/test_oracle.py`) and `streamlit/tests/`.

### Fixed

- **Navigator preview failed on a view with a named filter**: the preview probe selected
  every dimension without `GROUP BY`, and Snowflake answers a bare named filter with an
  internal error (000603). The probe now leaves filters out, and a failing probe only
  turns off the preview filter.
- **Slicer on a named filter defined under FACTS failed (000603)**: the slicer's value
  list selected the filter column alone with no `GROUP BY`. A fact-level filter now gets
  a `GROUP BY`, so the slicer lists true and false.
- **Boolean slicers didn't fold in Desktop**: Desktop filters a boolean column as
  `Value.NullableEquals(Int64.From([col]), 1)` (0 for false), which the filter parser
  rejected, so selecting a value fetched every row of the view and filtered it locally.
  It now folds to `WHERE "col" = TRUE` (or `FALSE`) when the column is `BOOLEAN`; the same
  shape on a number column still filters locally.
- **Generated models rounded high-scale numbers**: the PBIT/TMDL generator mapped every
  `NUMBER` to Fixed decimal, which keeps 4 decimal places, so `NUMBER(36,6)` showed
  14.9654 instead of 14.965436. A scale above 4 now maps to double.
- **COUNTROWS returned 0 for a NULL group**: it rendered as `COUNT("<dimension>")`, which
  skips NULLs, so the group where the counted dimension is NULL showed 0. It now renders
  as `COUNT(IFF("<dimension>" IS NULL, 0, 1))`.
- **Wrong totals from unmappable aggregates**: `OnGroup` used to substitute a metric
  by position when it couldn't map an aggregate. It now maps the aggregate or raises
  an error.
- **Filters on aggregated columns** (for example `[Revenue] > 0` after grouping, as a
  visual-level measure filter produces) were put in the inner `WHERE` and failed
  with 000990. They now apply after aggregation.
- **LIKE escaping**: `FormatSqlValue` didn't double backslashes, so the escaped
  pattern from `Text.Contains(x, "a_b")` reached Snowflake as a wildcard. Numbers are
  now formatted with the invariant culture.
- The `role` argument wasn't passed to the driver; `useHighPrecision` and
  `dateTimePrecision` were ignored.
- The query tag and ADBC application name reported version 3.0; they now use the
  connector version.
- Removed dead modules from the `.mez`.

## [3.3.2] - 2026-08-11

### Added

- **Test suite** (`tests/`): PQTest query pack, a live Python integration
  suite against `snowflake-connector-python`, and a DAX Studio end-to-end
  query pack (`tests/dax-studio/`) that exercises real DirectQuery execution
  through a live Power BI Desktop session. See `tests/README.md`.
- **PQTest folding case for `Table.Group` -> `Table.Sort` -> `Table.FirstN`**
  (`tests/pqtest/queries/04-folding/Folding-GroupSortFirstN.query.pq`): proves
  the connector's M layer folds this chain to a single
  `GROUP BY ... ORDER BY ... LIMIT` Snowflake query (run with
  `--failOnFoldingFailure`). Added while investigating the known limitation
  below, to guard against a regression at the connector layer even though the
  Analysis Services-level limitation is out of the connector's control.

### Known limitations

- **`TOPN` over a grouped `SUMMARIZECOLUMNS` result does not fold in Power BI
  Desktop DirectQuery**: `tests/dax-studio/queries/11-large-limit.dax`
  (groups by two dimensions, then `TOPN(200, ...)`) can fail with
  *"The resultset of a query to external data source has exceeded the
  maximum allowed size of '1000000' rows"* on high-cardinality groupings.
  Investigated via live `QUERY_HISTORY` evidence: Snowflake received
  `SELECT ... GROUP BY 1, 2 LIMIT 1000001` (Analysis Services' own
  DirectQuery cap-probe pattern) with no `ORDER BY`/`LIMIT 200` folded in -
  meaning AS decided to materialize the entire grouped result locally and
  perform the sort/TOPN itself, rather than pushing those steps to the same
  query as the (successfully folded) `GROUP BY`. Ruled out a connector bug
  two ways: (1) temporarily declaring the previously-omitted
  `{"Table.Group", null}` DirectQuery capability produced byte-identical SQL,
  so the capabilities table isn't gating this decision (`OnGroup` already
  folds without it); (2) a PQTest probe of the same
  `Table.Group`/`Table.Sort`/`Table.FirstN` chain, run directly against the
  connector's M layer with `-foff`, folds correctly and returns exactly 200
  rows. The gap is in Analysis Services' own DirectQuery fold-negotiation for
  this query shape, not in the connector. Documented in README.md "Known
  Limitations"; `Run-DaxStudioTests.ps1` now excludes this query from the
  pass/fail gate (kept as a live check so a future AS fix would be noticed).
- **`COUNTROWS()` reflects the semantic view's own row grain, not underlying
  fact counts**: verified all 12 `tests/dax-studio/queries/*.dax` outputs for
  analytical correctness against known TPC-H SF=1 reference data.
  `05-countrows.dax` (`COUNTROWS(SV_REGIONAL_SALES)` grouped by
  `REGION_NAME`) returns `1` for every region, and `12-countrows-with-metric.dax`
  (`COUNTROWS(SV_CUSTOMER_ORDERS)` grouped by `CUSTOMER_NAME`) returns `1`
  for every one of the 150,000 customers, including customers with no
  orders. Both are correct, not bugs: `SV_REGIONAL_SALES` and
  `SV_CUSTOMER_ORDERS` are pre-aggregated to those exact grains, so
  `COUNTROWS` at that grain is mathematically guaranteed to be `1`.
  Documented in README.md "Known Limitations" with the recommended
  workaround (use a `SUM` over a dedicated count measure, e.g.
  `ORDER_COUNT`, instead of `COUNTROWS()`, when a true fact count is
  needed).

### Fixed

- **"Basic filtering: Unable to obtain the list of items"**: this turned out
  to be two stacked bugs.

  1. `ParseAggregateRecord`'s `IsRowCount` detection
     (`connector/src/SnowflakeSemanticViews.pq`) only matched a bare
     `Table.RowCount` reference, but Power Query's DirectQuery fold
     negotiation for our declared `{"Table.RowCount", null}` capability
     hands `OnGroup` a lambda wrapper instead - `(t) => Table.RowCount(t)` -
     confirmed via a live mashup trace's `SqlExpressionTranslator/Translate`
     entry. Undetected, this fell through to the position-based metric
     fallback, wrapping an unrelated metric in `AGG()` against the grouped
     dimension and tripping Snowflake's semantic-view granularity check
     (`010956 (22023): ... higher level of granularity ...`) for two
     unrelated columns. Fixed by adding a probe-based detection: call the
     candidate function against a zero-column, 3-row table and check the
     result is `3` - only a true row-counter ignores columns entirely and
     succeeds; any column-referencing aggregate (`SUM`/`AVERAGE`/etc.)
     errors out and is safely rejected.

  2. Once `IsRowCount` correctly detected, the connector emitted literal
     `COUNT(*)` for the aggregate - but Snowflake Semantic Views reject bare
     `COUNT(*)` (and `AGG(COUNT(*))`, `AGG(*)`, `AGG(1)`) as an invalid
     metric expression (`010274 (42601): ... Invalid metric expression`).
     Per Snowflake's documented ad-hoc-metric syntax, the correct pattern is
     `COUNT(<dimension_or_fact_column>)` with no `AGG()` wrapper. Fixed by
     threading a `rowCountColumn` (the first available grouped
     dimension/fact source column) from `GenerateSemanticViewQuery` into
     `BuildSelectExpression`, so `COUNTROWS` now renders as e.g.
     `COUNT("ORDER_YEAR")` instead of `COUNT(*)`.

  Both fixes are covered by new `RunUnitTests()` regression cases and were
  confirmed live: `snow sql` against the exact generated SQL returned
  correct per-group row counts, and basic filtering now works end-to-end in
  Power BI Desktop.

- **DAX Studio test runner couldn't attach to a running Desktop session**:
  `dscmd.exe`'s `-s` server parameter only matches an open Power BI Desktop
  instance by the `.pbip`'s bare filename, not its full path, and `-d
  <database>` must be omitted entirely - dscmd resolves the AS catalog
  itself once it matches the instance; the Desktop-visible friendly name
  isn't a valid catalog name to pass explicitly. `Run-DaxStudioTests.ps1`
  was passing the full path plus an explicit database name, so every query
  failed with "Unable to find a running Power BI Desktop instance...".
  Fixed by passing `Split-Path $PbipPath -Leaf` to `-s` and dropping
  `-DatabaseName` from the script.
- **DAX Studio fixture (`tests/dax-studio/SnowflakeConnectorFixture.*`) was
  stale**: rebuilt from a manually-verified, live-connected Power BI Desktop
  project. The real `SV_REGIONAL_SALES` semantic view has grown to 16
  columns (previously assumed 8); TMDL/report/pbip files updated to match.

## [3.3.1] - 2026-08-10

### Fixed

- **Issue #7 - "Error fetching data when filter with single value selected"**:
  Snowflake rejects `ORDER BY` over a semantic-view dimension that isn't in the
  SELECT/GROUP BY list (`002024 (42601): ... is not a valid order by
  expression`). When a dimension filter is narrowed to a single value, Power
  BI's engine drops that column from the projection (it's provably constant)
  but keeps the sort spec, orphaning the `ORDER BY` term - two or more
  selected values kept the column projected, so the bug only showed with a
  single-value filter. `BuildOrderByClause`
  (`connector/src/SnowflakeSemanticViews.pq`) now resolves every sort key to
  its 1-based ordinal position in the actual SELECT list (matching the
  existing `GROUP BY` convention) instead of emitting a bare quoted
  identifier, trying the raw name, a `StripTablePrefix`'d name, and a
  reverse `aliasMap` lookup (for sorting by a metric's source name when the
  projection carries a Power BI alias like `a0`) in turn. A sort key that
  resolves to nothing is dropped (with a `BuildOrderByClause/DroppedSortKey`
  diagnostic trace) rather than emitted as an invalid `ORDER BY` term.

## [3.3.0] - 2026-07-07

### Added

- **MSI installer build project** (`connector/installer/`): WiX Toolset 6.0.2
  source (`Product.wxs`, `installer.wixproj`, `License.rtf`) for
  `SnowflakeSemanticViewsConnector.msi`, previously only available as a
  prebuilt binary with no source in this repo. Builds with
  `dotnet build connector/installer -c Release`, embedding
  `connector/SnowflakeSemanticViews.mez` and installing per-user to
  `Documents\Power BI Desktop\Custom Connectors\`. Rebuilt both installer
  copies (`connector/SnowflakeSemanticViewsConnector.msi` and the
  Streamlit-served `streamlit/assets/SnowflakeSemanticViewsConnector.msi`,
  which had drifted to stale v3.2.0 and v3.0.0 payloads respectively) and
  refreshed `streamlit/assets/SnowflakeSemanticViews.mez` to match
  `connector/SnowflakeSemanticViews.mez`, all now on v3.3.0.
- PQTest integration test suite (`tests/pqtest/`): executes the connector's
  actual M code end-to-end through the Power Query SDK's PQTest.exe against
  a live Snowflake account, with committed `.query.pqout` snapshots
  (verified byte-deterministic against the static `TPCH_RICH_DB` fixtures).
  Five categories, all passing (22/22): offline unit/SQL-generation tests
  (`RunUnitTests`/`TestParseServer`/`TestGenerateSQL`), live
  navigation/schema metadata, live data correctness (including the four
  issue #4 `SV_EDGE_*` regression views), query-folding gating
  (`--failOnFoldingFailure`), and expected-error negatives (wrapped in
  `try`, since PQTest treats raw errors as failures). The connector `.mez`
  is rebuilt from `connector/src/` before each run, validating the
  published readable source. Includes scripts for PQTest.exe acquisition
  (`Install-PQTools.ps1`), credential setup reusing the snow CLI PAT
  (`Set-PQCredential.ps1`), and fixture verification
  (`Verify-Fixtures.ps1`).

### Removed

- **Dev-credentials toggle** (`USE_DEV_CREDENTIALS`/`DEV_CREDENTIALS`) in
  `connector/src/SnowflakeSemanticViews.pq`: the flag was already hardcoded
  to `false` and no code path (including the PQTest live suite, which
  authenticates through the production `Extension.CurrentCredential()`
  path via a real PAT registered with `Set-PQCredential.ps1`) relied on it.
  `GetCredentials` now always uses the production authentication path.

### Fixed

- **Bare multi-segment account identifiers dropped their region**: a
  server value like `<account>.<region>.aws` (no
  `.snowflakecomputing.com` suffix) was parsed by the connector's
  `ParseSnowflakeServer` as just the first segment, so no ADBC
  `uri.host` override was set and the driver built a host without the
  region - connecting to the wrong host. The connector now appends the
  standard suffix and preserves the region for such identifiers.
  Single-segment identifiers (`myaccount`, `myorg-myaccount`) are
  unchanged. The Python mirror
  (`streamlit/utils/host_builder.py:build_snowflake_host`) had the
  related inverse bug - passing a multi-segment identifier together
  with a `region` produced a double-region host - and now only injects
  the region for single-segment locators.
- **Generated M navigation no longer hangs when a semantic view,
  schema, or database is missing**: the PBIT/TMDL generators emitted
  raw nav-table key lookups (`Source{[name="..."]}[Data]`); on a
  dropped/renamed object the mashup engine's key-miss error embeds the
  entire nav table, forcing evaluation of every sibling entry (observed
  under PQTest as an out-of-memory failure after ~40 minutes). All four
  custom-connector M templates now emit defensive
  `Table.SelectRows` + `Table.IsEmpty` lookups (shared helper
  `build_defensive_custom_m_lines`) that fail fast, in seconds, with a
  clear qualified-name error. Covered by new fast negative PQTest
  snapshots (`Neg-BadDatabase-Defensive`, `Neg-BadViewName-Defensive`)
  and pytest `test_m_expression_generation.py`. Native-connector
  (`Snowflake.Databases`) templates are unchanged.

### Changed

- Connector navigation hardening: `GetSchemasForDatabase` and
  `GetTablesForSchema` now wrap their eager `SHOW` metadata queries in
  `try` (mirroring the existing `GetDatabases` wrap) and surface a
  traced `DataSource.Error` naming the missing database/schema instead
  of an opaque driver error.

### Known issues

- **Raw nav-table key lookups remain an engine-level hazard**: M code
  that navigates the connector's nav table with a raw key lookup
  (`Source{[name="..."]}[Data]`) on a missing key still triggers the
  mashup engine's expensive key-miss error path (every sibling entry is
  evaluated before failing). The connector and all generated M avoid
  the pattern as of this release; the hazard is documented by the
  excluded regression tests
  (`tests/pqtest/queries/05-negative/*.ignore`). Hand-written M against
  the connector should use the defensive `Table.SelectRows` +
  `Table.IsEmpty` pattern instead.

### Added

- **Readable source published** (#5): the Power BI connector's M source
  (`connector/src/*.pq`/`*.pqm`) and the Streamlit PBI Template Generator's
  Python source (`streamlit/`) are now published unminified, alongside a
  `connector/build.ps1` script that rebuilds `SnowflakeSemanticViews.mez`
  from source. Previously only a minified/compiled build was shipped.
- **Local authentication for the Streamlit app** (#3): a connection form
  (Password, Key-pair file, or Browser/SSO) is shown when no
  `connections.toml` entry is found or the named connection doesn't
  exist, instead of a dead-ended error. A "Reconnect to Snowflake"
  sidebar button is available when running outside Snowflake, and
  cached sessions are checked for liveness before reuse.
- Test suite: pytest unit tests (`streamlit/tests/`), a live-Snowflake
  integration test script (`tests/integration/`) covering the
  connector's generated SQL shapes, a ported DAX Studio query pack
  (`tests/dax-studio/`, Windows/Power BI Desktop only), an M connector
  self-test (`SnowflakeSemanticViews.RunUnitTests()` /
  `TestParseServer`), ruff linting, and a GitHub Actions CI workflow.
- `tpch_sample_data/04_edge_case_svs.sql`: permanent regression fixtures
  for issue #4 (see below).
- `LICENSE` file (MIT, matching the license already referenced in
  `README.md`).

### Fixed

- **Crash on missing metadata value** (#6): `escape_m_string` in the
  Streamlit app's TMDL/PBIT generators raised
  `AttributeError: 'NoneType' object has no attribute 'replace'` when a
  column comment or other optional metadata field was `None`. It now
  returns an empty string for `None` input.
- **Warehouse not detected** (#6, root cause): `get_connection_info`
  checked the truthiness of the SQL result *list* (always non-empty)
  instead of the warehouse *value* (which can be `NULL`), so a session
  with no active warehouse silently defaulted to a fake `"XSMALL"`
  instead of prompting the user. The app now detects a missing
  warehouse and offers a warehouse override in the UI.
- **PrivateLink / legacy locator host handling on the Streamlit app
  side** (#1, #2): the app built Snowflake hostnames as
  `{account}.snowflakecomputing.com` in four places, with no PrivateLink
  or region handling - dropping the region for legacy locator accounts
  and mangling PrivateLink hosts embedded in generated M code. All host
  construction is now centralized in `streamlit/utils/host_builder.py`,
  mirroring the connector's own `ParseSnowflakeServer` semantics
  (the connector side of #1/#2 was already fixed in 3.2.0).
- Raw f-string SQL identifier interpolation in `metadata_fetcher.py`
  (e.g. `f'SHOW SCHEMAS IN DATABASE "{database}"'`) replaced with
  `validation.escape_identifier` / `build_qualified_name` throughout,
  so database/schema/object names containing quotes are handled safely.
- `WIZARD_TOTAL_STEPS`/`WIZARD_STEP_GENERATE` in `config.py` no longer
  reference a retired 4th wizard step (`step_semantic.py`, dead code
  with its `@register_page` decorator already commented out) - removed
  the dead files and corrected the constants to match the 3-step wizard.

### Investigated (not reproduced)

- **Issue #4** ("invalid identifier" when a semantic view's logical
  dimension/metric name differs from its physical column): extensively
  investigated against a live account (Snowflake 10.23.103) using the
  exact SQL shapes the connector generates - bare `SELECT logical_name`,
  `AGG()` wrapping, `WHERE` filters, multi-hop relationship dimensions,
  the metric-filter outer-subquery wrap, SQL-defined inline logical
  tables, and mixed-case/space-containing quoted names. None reproduced
  the reported error; Snowflake's documented
  `SELECT logical_name FROM semantic_view` syntax resolves the logical
  name to its underlying expression correctly in every case tested.
  Kept as a permanent regression fixture
  (`tpch_sample_data/04_edge_case_svs.sql` +
  `tests/integration/run_integration_tests.py`) rather than a code
  change, since no reproducible defect was found to fix.

### Documentation corrections

- The 3.1.0 changelog entry's "Role parameter support" claim does not
  match the current connector source, which explicitly notes
  `adbc.snowflake.sql.role` is *not* implemented (would require a new
  UI parameter). Session-level role selection is not currently
  supported by the connector; use a default role on the Snowflake user
  instead.

## [3.2.0] - 2026-03-27

### Fixed

- **PrivateLink connections failing**: The ADBC driver was not receiving the full hostname for PrivateLink URLs, causing connection errors. The connector now correctly sets the host for all PrivateLink formats.
- **Legacy locator URLs stripped of region**: Server URLs like `exxxo.west-europe.azure.snowflakecomputing.com` were reduced to `exxxo.snowflakecomputing.com`, causing 404 errors. The connector now preserves the full hostname for legacy locator formats.
- **TLS certificate mismatch on PrivateLink**: Account identifiers were being uppercased, which propagated to hostnames and caused TLS certificate validation failures. Hostnames now preserve their original case.

### URL Format Support

The connector now correctly handles all Snowflake server URL formats:

| Format                | Example                                                  | Status    |
| --------------------- | -------------------------------------------------------- | --------- |
| Org account name      | `orgname-acct.snowflakecomputing.com`                  | Supported |
| Legacy locator        | `exxxo.west-europe.azure.snowflakecomputing.com`       | Fixed     |
| PrivateLink (org)     | `orgname-acct.privatelink.snowflakecomputing.com`      | Fixed     |
| PrivateLink (locator) | `xy12345.eu-west-1.privatelink.snowflakecomputing.com` | Fixed     |

## [3.1.0] - 2025-12

### Added

- PrivateLink connection support.
- KeyPair authentication alongside PAT and OAuth.
- Configurable connection and command timeouts via UI parameters.
- High precision toggle for numeric value handling.
- DateTime precision option (microseconds / nanoseconds).
- Role parameter support (optional, for session-level Snowflake role).
- Query folding support for date, text, numeric, and aggregate functions.
- Filter expression parsing for WHERE clause generation.
- Error handling for warehouse suspended, OAuth expiration, and validation errors.

### Changed

- Migrated all query execution to ADBC with session-aware queries.
- Connection pooling for improved performance.
- Query tagging with JSON metadata for Snowflake query history.

## [3.0.0] - 2025-11

### Breaking Changes

- **Standard tables disabled**: The custom connector now only supports semantic views. Standard tables/views should use Power BI's native Snowflake connector.

### Added

- Full multi-tool ecosystem: Power BI, Tableau, Excel, Qlik, MicroStrategy support.
- Streamlit PBIT generator app for dual-source reports.

## [2.0.0]

### Added

- ADBC (Arrow Database Connectivity) migration from ODBC for faster data transfer.
- DirectQuery support for real-time queries.

### Fixed

- Column alias mismatch errors ("field 'a0' not found") eliminated by ADBC migration.

## [1.0.0]

### Added

- Initial Power BI custom connector for Snowflake Semantic Views.
- Navigation hierarchy: Databases, Schemas, Semantic Views.
- Metadata discovery via SHOW SEMANTIC DIMENSIONS/METRICS/FACTS.
- Standard SQL query generation with AGG() functions.
