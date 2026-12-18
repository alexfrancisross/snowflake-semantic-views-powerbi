# Rebuilds the connector .mez and runs the full PQTest suite category by
# category, comparing each query's live output against the committed
# .query.pqout golden snapshot (via PQTest `compare`), writing TRX +
# per-test JSON results into tests/pqtest/results/. Assumes
# Set-PQCredential.ps1 has already been run against this .mez path
# (PQTest credentials key off the connector extension file + data source).
#
# Usage:
#   pwsh tests/pqtest/Run-PQTests.ps1
#   pwsh tests/pqtest/Run-PQTests.ps1 -SkipBuild
#   pwsh tests/pqtest/Run-PQTests.ps1 -Only 01-unit,06-preview
#
# To regenerate golden .pqout snapshots after an intentional SQL-generation
# change, re-run with -UpdateSnapshots. PQTest's `compare -ofp` only writes
# snapshots that don't exist yet, so this evaluates the queries in a scratch
# folder and copies the fresh .pqout files over the old ones. Review the diff
# before committing.

param(
    [string]$PQTestPath,
    [string]$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path,
    [switch]$SkipBuild,
    [switch]$UpdateSnapshots,
    # Run only these categories (folder names under queries\). Default: all.
    [string[]]$Only
)

$ErrorActionPreference = "Stop"

if (-not $PQTestPath) {
    $PQTestPath = & (Join-Path $PSScriptRoot "Install-PQTools.ps1")
}

$MezPath = Join-Path $RepoRoot "connector\SnowflakeSemanticViews.mez"

if (-not $SkipBuild) {
    Write-Host "Rebuilding connector.mez..." -ForegroundColor Cyan
    & (Join-Path $RepoRoot "connector\build.ps1")
    if (-not $?) {
        throw "connector/build.ps1 failed"
    }
}

$MezPath = (Resolve-Path $MezPath).Path
$ResultsRoot = Join-Path $PSScriptRoot "results"
$Timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
$RunResultsDir = Join-Path $ResultsRoot $Timestamp
New-Item -ItemType Directory -Path $RunResultsDir -Force | Out-Null

$categories = @(
    @{ Name = "01-unit";     FoldingCheck = $false },
    @{ Name = "02-metadata"; FoldingCheck = $false },
    @{ Name = "03-data";     FoldingCheck = $false },
    @{ Name = "04-folding";  FoldingCheck = $true },
    @{ Name = "05-negative"; FoldingCheck = $false },
    @{ Name = "06-preview";  FoldingCheck = $false }
)

if ($Only) {
    $categories = @($categories | Where-Object { $Only -contains $_.Name })
}

# Queries left out of the run, as "<category>/<name>" => reason. A category with skipped
# queries is compared from a scratch copy without them, since PQTest takes a whole folder.
$SkippedQueries = @{
    "02-metadata/Nav-SemanticViews-List.query.pq" = "SV_REGIONAL_SALES was recreated outside the repo fixtures (2026-12-18) with a filter and variables, which adds a (parameters) item"
    "02-metadata/SV-RegionalSales-Schema.query.pq" = "SV_REGIONAL_SALES was recreated outside the repo fixtures (2026-12-18); its columns now type as any"
}

$overallFailures = @()

foreach ($category in $categories) {
    $categoryDir = Join-Path $PSScriptRoot "queries\$($category.Name)"
    if (-not (Test-Path $categoryDir)) {
        Write-Host "Skipping $($category.Name) (no queries directory found)." -ForegroundColor Yellow
        continue
    }

    $trxPath = Join-Path $RunResultsDir "$($category.Name).trx"
    Write-Host ""
    Write-Host "=== Running category: $($category.Name) ===" -ForegroundColor Cyan

    if ($UpdateSnapshots) {
        # compare -ofp writes a snapshot only when none exists, so evaluate the queries in a
        # scratch folder without snapshots and copy the new ones back.
        $scratch = Join-Path ([System.IO.Path]::GetTempPath()) ("pqtest-snapshots-" + [guid]::NewGuid())
        New-Item -ItemType Directory -Path $scratch -Force | Out-Null
        Copy-Item (Join-Path $categoryDir "*.query.pq") $scratch
        $updateArgs = @("compare", "-e", $MezPath, "-q", $scratch, "-ofp", $scratch)
        if ($category.FoldingCheck) { $updateArgs += "-foff" }
        & $PQTestPath @updateArgs | Out-Null
        $written = 0
        foreach ($snapshot in Get-ChildItem $scratch -Filter "*.query.pqout") {
            Copy-Item $snapshot.FullName (Join-Path $categoryDir $snapshot.Name) -Force
            $written++
        }
        $missing = @(Get-ChildItem $scratch -Filter "*.query.pq" | Where-Object { -not (Test-Path ($_.FullName + "out")) })
        foreach ($m in $missing) {
            Write-Host "  NO SNAPSHOT: $($m.Name)" -ForegroundColor Red
            $overallFailures += "$($category.Name)/$($m.Name)"
        }
        Remove-Item $scratch -Recurse -Force
        Write-Host "$($category.Name): wrote $written snapshot(s)" -ForegroundColor Green
        continue
    }

    $queryDir = $categoryDir
    $skipped = @($SkippedQueries.Keys | Where-Object { $_.StartsWith("$($category.Name)/") } | Sort-Object)
    if ($skipped.Count -gt 0) {
        $queryDir = Join-Path ([System.IO.Path]::GetTempPath()) ("pqtest-run-" + [guid]::NewGuid())
        New-Item -ItemType Directory -Path $queryDir -Force | Out-Null
        $skippedNames = @($skipped | ForEach-Object { $_.Substring($category.Name.Length + 1) })
        foreach ($file in Get-ChildItem $categoryDir -Filter "*.query.pq*") {
            $queryName = $file.Name -replace "out$", ""
            if ($skippedNames -notcontains $queryName) { Copy-Item $file.FullName $queryDir }
        }
        foreach ($s in $skipped) {
            Write-Host "  SKIPPED: $($s.Substring($category.Name.Length + 1)) - $($SkippedQueries[$s])" -ForegroundColor Yellow
        }
    }

    $args = @("compare", "-e", $MezPath, "-q", $queryDir, "-fomof", "-trx", $trxPath)
    if ($category.FoldingCheck) {
        $args += "-foff"
    }

    $rawOutput = & $PQTestPath @args
    $exitCode = $LASTEXITCODE
    if ($queryDir -ne $categoryDir) { Remove-Item $queryDir -Recurse -Force }

    $rawOutput | Out-File -FilePath (Join-Path $RunResultsDir "$($category.Name).json") -Encoding utf8

    try {
        $parsed = $rawOutput | ConvertFrom-Json
    } catch {
        Write-Host "Could not parse output for $($category.Name) as JSON - treating as failure." -ForegroundColor Red
        $overallFailures += $category.Name
        continue
    }

    $passed = @($parsed | Where-Object { $_.Status -eq "Passed" })
    $failed = @($parsed | Where-Object { $_.Status -ne "Passed" })

    Write-Host "$($category.Name): $($passed.Count) passed, $($failed.Count) failed, $($skipped.Count) skipped (exit code $exitCode)" -ForegroundColor $(if ($failed.Count -eq 0) { "Green" } else { "Red" })

    foreach ($f in $failed) {
        Write-Host "  FAILED: $($f.Name) - $($f.Status)" -ForegroundColor Red
    }

    if ($failed.Count -gt 0) {
        $overallFailures += $category.Name
    }
}

Write-Host ""
if ($overallFailures.Count -gt 0) {
    Write-Host "PQTest suite FAILED in categories: $($overallFailures -join ', ')" -ForegroundColor Red
    Write-Host "Results written to $RunResultsDir" -ForegroundColor White
    exit 1
}

Write-Host "PQTest suite passed across all categories." -ForegroundColor Green
Write-Host "Results written to $RunResultsDir" -ForegroundColor White
