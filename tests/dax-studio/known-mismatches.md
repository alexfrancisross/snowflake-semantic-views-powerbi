# Known mismatches in the pbisv diff (DAX queries 18-30)

Run with `tests/tools/run_pbisv.py`. Leg A = Power BI Desktop through this connector, B = the
Snowflake XMLA endpoint (private preview), C = `SEMANTIC_VIEW()` SQL. Every A and C result below was
checked against base-table SQL (`tests/integration/test_oracle.py`). A difference between B and
A/C is therefore an XMLA endpoint gap, not a connector bug.

Observed 2026-12-17: endpoint `XMLAENDPOINT` on the test account, Desktop 2.160 on the VM signed in
as `PBI_SVC` (`PBI_SVC_ROLE`), pbisv truth = leg A. Re-run 2026-12-18 on the build that passes variables as
FROM-clause arguments (cfdd13e): every query gave the same result.

| Query | A (Desktop) | B (XMLA) | C (SQL) | Cause |
|---|---|---|---|---|
| 18, 19, 20 named filters, 25 `IS_ENUM` | Pass | Pass | Pass | |
| 21 derived metric, 29 `IMPORTS` | Pass | Within tolerance | Pass | XMLA returns four decimal places. |
| 22 variables, `MinPrice` parameter | PREMIUM 28,824,562,037.13 / 85,937 (oracle) | Error: `COUNT_IF requires a boolean expression` | View defaults (1,500,000 rows) | XMLA doesn't support semantic view variables. pbisv's SQL leg can't pass the M parameter, so it runs with the defaults. |
| 23 variables, defaults | 1,500,000 | Error, as 22 | 1,500,000 | As 22. |
| 24 measure filter | Pass | Pass | Not sent | pbisv doesn't translate `FILTER` over a measure to SQL. |
| 26 semi-additive | AMERICA 1700 | 5500 (sum of all snapshots) | 1700 | XMLA ignores `NON ADDITIVE BY`. |
| 27 many-to-many | AUTOMOBILE 150 | 1660 | 150 | XMLA fans the many-to-many join out instead of resolving it. |
| 28 LOD | 14.965436 | 14.9654 | 14.965436 | Within tolerance: XMLA returns four decimal places. Until 2026-12-18 the generator mapped every NUMBER to Fixed decimal, which rounded Desktop to 14.9654 too; a scale above 4 now maps to double. |
| 30 aggregate over a fact | AFRICA avg 151,274.6875 (oracle 151,274.68745935) | 151,626.0496 | Not sent | XMLA averages over a different grain. The connector folds `AVERAGE` to `SUM`/`COUNT` and matches the oracle. pbisv doesn't translate an implicit `AVERAGE` next to a metric to SQL. |

Results (JSON, HTML, JUnit) from the Desktop run are in `results/pbisv-desktop/` (not committed).

Desktop leg timeouts: on the Parallels VM (x64 Desktop emulated on ARM) a Desktop query can take
over 200 seconds, almost all of it in Desktop's engine; the Snowflake queries take under 2 seconds.
pbisv stops a query after 300 seconds, so one query may report a timeout ERROR in a run (18 or 19
on 2026-12-18). Re-run it alone: 19 gave F 139123, O 139661, P 7161 in 225 seconds, as the SQL leg.
