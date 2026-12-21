# Power BI Desktop checks for a release (VM, Desktop 2.160)

The automated suites (RunUnitTests, PQTest 01-06, `pytest tests/integration streamlit/tests`)
run without Desktop. These checks need a person at Desktop. Put screenshots in
`tests/dax-studio/results/`.

## Setup (once per VM)

1. Install the new MSI (`connector\SnowflakeSemanticViewsConnector.msi`), or run
   `connector\build.ps1 -Deploy`.
2. File > Options > Security > Data Extensions: "Allow any extension to load without validation".
3. Restart Desktop.
4. The role Desktop signs in with needs USAGE on `TPCH_RICH_SVS_V2` and `TPCH_RICH_TABLES_V2`,
   SELECT on the v2 tables and SELECT, REFERENCES on the v2 semantic views. Otherwise the v2
   tables fail with "Semantic view ... not found" and pbisv's Desktop leg times out. Granted to
   `PBI_SVC_ROLE` on 2026-12-17.

## Checks

Status for 3.4.0 (2026-12-18/19, Desktop driven from the Mac): all checks done.

- 1: pass. The hexagon shows in Get Data (`img/get-data-connector.png`), and the installed MSI's
  Add/Remove Programs icon is byte-identical to `connector/installer/SemanticView.ico`. Data
  source settings shows Desktop's generic data source icon: the data source kind record has no
  icon field, so a custom connector can't change it.
- 2: pass; the Navigator lists both `(parameters)` items (`img/navigator-data-preview.png`).
- 3: pass. The `SV_V2_ORDERS` preview failed with Snowflake internal error 000603 until the
  preview probe stopped selecting named filters (8c25e3d); it loads now.
- 4: **fails by Desktop design**. A table loaded through Get Data has no column descriptions in
  the model (`INFO.VIEW.COLUMNS()`), so there is no tooltip. The same table from the generated
  TMDL/PBIT has them all. README and CHANGELOG say so.
- 5: pass after two fixes found with a real slicer (DAX query 18 matched only because Desktop
  filtered locally). The slicer's value list on a FACTS-level filter failed with 000603 until it
  got a `GROUP BY`. Selecting a value sent `Value.NullableEquals(Int64.From([URGENT_ONLY]), 1)`,
  which didn't fold, so Desktop fetched all 1,500,121 rows. Both are fixed: the slicer lists
  False/True and True sends `WHERE "URGENT_ONLY" = TRUE` (5 rows); test
  `Folding-NamedFilterSlicer` and `test_named_filter_slicer_values`.
- 6: pass. A `Prices` table `{100000, 300000, 450000}` bound to `MinPrice` (the column must be
  Decimal number; Whole number drops the binding), with a single-select page filter at 450000:
  the visual sent `"SV_V2_VARIABLES"("MIN_PRICE" => 450000::NUMBER(38,0))` and showed PREMIUM
  328 / 153,608,070.08 and STANDARD 1,499,672 / 226,675,698,377.38, as SQL. A DAX query from an
  external tool (`TREATAS` on the bound column) does not set the parameter; only report
  filters and slicers do. `ORDER_PRICE` (a fact) next to `PRICE_TIER` loads.
- 7: covered by PQTest `Neg-MissingRequiredVariable`.
- 8: pass. The generated PBIT for `SV_V2_ORDERS` opens and refreshes in DirectQuery with no
  prompts. In Desktop's model every column has its description and a display folder by logical
  table, the linguistic schema has "sales", and revenue by region returns 1,500,000 orders.

| # | Check | Pass when |
|---|---|---|
| 1 | Get Data > search "Snowflake Semantic Views" | The new hexagon icon shows in Get Data and Add/Remove Programs. (Data source settings always shows Desktop's generic icon for a custom connector.) |
| 2 | Navigator > `TPCH_RICH_DB` > `TPCH_RICH_SVS_V2` | `SV_V2_VARIABLES (parameters)` and `SV_V2_REQUIRED_VAR (parameters)` appear as function items next to the views. |
| 3 | Preview `SV_SUPPLY_CHAIN` and `SV_LINEITEM_DETAIL` | Previews load. Checked 2026-12-17 with PQTest (`Table.FirstN(view, 200)`): 80 × 9 and 200 × 22; the README limitation is reworded. |
| 4 | Load `SV_V2_ORDERS` in DirectQuery, hover a field in the Fields pane | Desktop doesn't keep connector descriptions on Get Data; the tooltip shows only for a model from the PBIT generator (check 8), e.g. `[Dimension · ORDERS] Order status: ... · Synonyms: status, fulfilment state`. |
| 5 | Slicer on `URGENT_ONLY`, select TRUE; table of `REGION_NAME`, `ORDER_COUNT` | Counts match `test_named_filter` in `tests/integration/test_oracle.py`. |
| 6 | Dynamic M parameter: open `tests/dax-studio/SnowflakeConnectorFixture.pbip`, add a disconnected table of prices, bind `MinPrice` to its column (Model view > column > Advanced > Bind to parameter), slicer on it | Changing the slicer changes `SV_V2_VARIABLES_PARAM` PRICE_TIER totals. At 300000: PREMIUM 28,824,562,037.13. A table of `PRICE_TIER` with `ORDER_PRICE` (a fact, summarised by Power BI) also loads: facts work next to dimensions on the `(parameters)` item since 3d81a33. |
| 7 | Card on `SV_V2_REQUIRED_VAR (parameters)` invoked with no value | Error: "Set a value for the required semantic view variable TARGET_YEAR." |
| 8 | Generate a PBIT from the Streamlit app for `SV_V2_ORDERS`, open it | It opens, refreshes, shows descriptions, display folders by logical table, and Q&A finds "sales" (a synonym of TOTAL_REVENUE). |

## DAX three-way diff

With the fixture `.pbip` open (complete the connector's PAT prompt):

```
uv run --project Z:\Snowflake\Repos\pbi-sv-reconcile python tests\tools\run_pbisv.py
```

Queries 18-30 cover the v3.4.0 features; known XMLA gaps are in `tests/dax-studio/known-mismatches.md`. The XMLA leg (B) needs the fixture views attached (done 2026-12-17 for `XMLAENDPOINT`)
to the XMLA endpoint, which changes a shared endpoint: confirm before running
`ALTER XMLA ENDPOINT ... ADD SEMANTIC VIEW`.
