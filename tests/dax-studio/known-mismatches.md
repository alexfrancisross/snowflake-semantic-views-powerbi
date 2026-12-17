# Known mismatches in the pbisv diff (DAX queries 18-30)

Run with `tests/tools/run_pbisv.py`. Leg A = Power BI Desktop through this connector, B = the
Snowflake XMLA endpoint (private preview), C = `SEMANTIC_VIEW()` SQL. Every C result below was
checked against base-table SQL (`tests/integration/test_oracle.py`). A difference between B and
C is therefore an XMLA endpoint gap, not a connector bug.

Observed 2026-12-17, endpoint `XMLAENDPOINT` on the test account.

| Query | B (XMLA) | C (SQL) and oracle | Cause |
|---|---|---|---|
| 22, 23 (`SV_V2_VARIABLES`) | Error: `COUNT_IF requires a boolean expression as argument` | Correct | The XMLA endpoint doesn't support semantic view variables: `COUNT_IF(INCLUDE_OPEN OR ...)` fails in query planning. Variables only work through this connector's `(parameters)` item and SQL. |
| 26 semi-additive | AMERICA `CLOSING_BALANCE` 5500 (sum of all snapshots) | 1700 (latest snapshot) | XMLA ignores `NON ADDITIVE BY`. |
| 27 many-to-many | AUTOMOBILE `TARGET_TOTAL` 1660 | 150 | XMLA fans the many-to-many join out instead of resolving it. |
| 21 derived metric, 28 LOD | Within tolerance | | XMLA returns four decimal places. |
| 24 measure filter | Not sent | | pbisv doesn't translate `FILTER` over a measure. Leg A only. |
| 30 aggregate over a fact | Not sent | | pbisv doesn't translate an implicit `AVERAGE` next to a metric. Leg A only. |

Queries 18, 19, 20 (named filters), 25 (`IS_ENUM`) and 29 (`IMPORTS`) match exactly on B and C.
