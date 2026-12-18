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

Status for 3.4.0 (2026-12-17): 3 done. The DAX diff (below) passed in Desktop, which covers the
data behind 5 and 6. Checks 1, 2 and 4-8 in the UI, plus retaking the README screenshots
`img/get-data-connector.png` and `img/navigator-data-preview.png`, are still open: they need
clicks in Desktop. 2 and 7 already pass in PQTest (`SV-V2-VariablesFunctionItem`,
`Neg-MissingRequiredVariable`).

| # | Check | Pass when |
|---|---|---|
| 1 | Get Data > search "Snowflake Semantic Views" | The new hexagon icon shows in Get Data, the Navigator and Data source settings. Add/Remove Programs shows it too. |
| 2 | Navigator > `TPCH_RICH_DB` > `TPCH_RICH_SVS_V2` | `SV_V2_VARIABLES (parameters)` and `SV_V2_REQUIRED_VAR (parameters)` appear as function items next to the views. |
| 3 | Preview `SV_SUPPLY_CHAIN` and `SV_LINEITEM_DETAIL` | Previews load. Checked 2026-12-17 with PQTest (`Table.FirstN(view, 200)`): 80 × 9 and 200 × 22; the README limitation is reworded. |
| 4 | Load `SV_V2_ORDERS` in DirectQuery, hover a field in the Fields pane | The tooltip shows the description, e.g. `[Dimension · ORDERS] Order status: ... · Synonyms: status, fulfilment state`. |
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
