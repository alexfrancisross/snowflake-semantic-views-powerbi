# Confirms the live TPCH_RICH_DB.TPCH_RICH_SVS and TPCH_RICH_SVS_V2 fixtures this test suite
# depends on actually exist, before spending time debugging PQTest/DAX
# failures that are really just "the test data isn't loaded".
#
# Usage:
#   pwsh tests/pqtest/Verify-Fixtures.ps1

param(
    [string]$ConnectionsTomlPath = (Join-Path $env:USERPROFILE ".snowflake\connections.toml"),
    [string]$ConnectionName = "default",
    [string]$Database = "TPCH_RICH_DB",
    [string]$Schema = "TPCH_RICH_SVS",
    [string]$V2Schema = "TPCH_RICH_SVS_V2"
)

$ErrorActionPreference = "Stop"

$expectedViews = @(
    "SV_CUSTOMER_ORDERS", "SV_CUSTOMER_VALUE", "SV_DAILY_SALES",
    "SV_EDGE_INLINE_TABLE", "SV_EDGE_LOGICAL_MISMATCH", "SV_EDGE_METRIC_FILTER", "SV_EDGE_QUOTED_MIXED_CASE",
    "SV_LINEITEM_DETAIL", "SV_MONTHLY_TRENDS", "SV_PRODUCT_PERFORMANCE", "SV_PRODUCT_SUPPLY",
    "SV_REGIONAL_SALES", "SV_SALES_ANALYSIS", "SV_SHIPPING_ANALYSIS",
    "SV_SUPPLIER_ANALYSIS", "SV_SUPPLIER_INVENTORY", "SV_SUPPLY_CHAIN"
)

# v3.4.0 feature fixtures (tpch_sample_data/05_v2_features.sql)
$expectedV2Views = @(
    "SV_V2_ACCOUNT_BASE", "SV_V2_IMPORTS", "SV_V2_LOD", "SV_V2_MANY_TO_MANY", "SV_V2_MATERIALIZED",
    "SV_V2_ORDERS", "SV_V2_RANGE", "SV_V2_REQUIRED_VAR", "SV_V2_SAMPLE_VALUES", "SV_V2_SEMI_ADDITIVE",
    "SV_V2_USING", "SV_V2_VARIABLES"
)

if (-not (Test-Path $ConnectionsTomlPath)) {
    throw "connections.toml not found at $ConnectionsTomlPath"
}

$pythonScript = @"
import json
import snowflake.connector as sc

# The connector reads connections.toml itself, so any authenticator works (PAT, key pair, SSO).
conn = sc.connect(connection_name='$ConnectionName')
cur = conn.cursor()

def views_in(schema):
    try:
        cur.execute('SHOW SEMANTIC VIEWS IN SCHEMA $Database.' + schema)
    except sc.errors.ProgrammingError:
        return []
    name_idx = [c[0] for c in cur.description].index('name')
    return sorted(r[name_idx] for r in cur.fetchall())

views = views_in('$Schema')
v2_views = views_in('$V2Schema')

cur.execute('SELECT COUNT(*) FROM $Database.TPCH_RICH_TABLES.LINEITEM')
lineitem_count = cur.fetchone()[0]

print(json.dumps({'views': views, 'v2_views': v2_views, 'lineitem_count': lineitem_count}))
"@

Write-Host "Querying live Snowflake account for TPCH_RICH_DB fixtures..." -ForegroundColor Cyan
$rawOutput = & python -c $pythonScript
if ($LASTEXITCODE -ne 0) {
    throw "Python fixture check failed:`n$rawOutput"
}
$result = $rawOutput | ConvertFrom-Json

$missing = @($expectedViews | Where-Object { $result.views -notcontains $_ }) +
    @($expectedV2Views | Where-Object { $result.v2_views -notcontains $_ } | ForEach-Object { "$V2Schema.$_" })
$unexpected = $result.views | Where-Object { $expectedViews -notcontains $_ }

Write-Host "Found $($result.views.Count) semantic views in $Database.$Schema (expected $($expectedViews.Count))." -ForegroundColor White
Write-Host "Found $($result.v2_views.Count) semantic views in $Database.$V2Schema (expected $($expectedV2Views.Count))." -ForegroundColor White
Write-Host "LINEITEM base table row count: $($result.lineitem_count)" -ForegroundColor White

if ($missing) {
    Write-Host "Missing semantic views:" -ForegroundColor Red
    $missing | ForEach-Object { Write-Host "  - $_" -ForegroundColor Red }
}
if ($unexpected) {
    Write-Host "Unexpected extra semantic views (not in the expected list, informational only):" -ForegroundColor Yellow
    $unexpected | ForEach-Object { Write-Host "  - $_" -ForegroundColor Yellow }
}

if ($missing -or $result.lineitem_count -eq 0) {
    Write-Host ""
    Write-Host "Fixtures incomplete. Run the tpch_sample_data scripts in order: snow sql -f tpch_sample_data/01_tpch_rich_tables.sql, then 02_, 03_, 04_ and 05_v2_features.sql (python tests/tools/run_fixture_sql.py tpch_sample_data/05_v2_features.sql tolerates preview features the account lacks)." -ForegroundColor Red
    exit 1
}

Write-Host "All expected fixtures present." -ForegroundColor Green
