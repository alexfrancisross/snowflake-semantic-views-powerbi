/*
 * Script: 99_teardown_v2.sql
 * Purpose: Remove the v3.4.0 feature fixtures created by 05_v2_features.sql
 *
 * Execution:
 *   snow sql -f 99_teardown_v2.sql
 */

USE DATABASE TPCH_RICH_DB;

-- Importing view first: SV_V2_IMPORTS depends on SV_V2_ACCOUNT_BASE
DROP SEMANTIC VIEW IF EXISTS TPCH_RICH_SVS_V2.SV_V2_IMPORTS;
DROP SCHEMA IF EXISTS TPCH_RICH_SVS_V2;
DROP SCHEMA IF EXISTS TPCH_RICH_TABLES_V2;
