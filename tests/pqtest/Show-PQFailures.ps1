# Prints expected vs actual output for every failed test in a Run-PQTests.ps1 run.
#
# Usage:
#   powershell -File tests/pqtest/Show-PQFailures.ps1            # latest run
#   powershell -File tests/pqtest/Show-PQFailures.ps1 -RunDir <results\yyyyMMdd-HHmmss>

param(
    [string]$RunDir,
    [int]$MaxChars = 3000
)

$ErrorActionPreference = "Stop"

if (-not $RunDir) {
    $RunDir = (Get-ChildItem (Join-Path $PSScriptRoot "results") -Directory | Sort-Object Name | Select-Object -Last 1).FullName
}

foreach ($file in Get-ChildItem $RunDir -Filter "*.json") {
    $tests = Get-Content $file.FullName -Raw | ConvertFrom-Json
    foreach ($t in @($tests)) {
        if ($t.Status -eq "Passed") { continue }
        Write-Output ("=== {0} / {1}: {2} ({3})" -f $file.BaseName, $t.Name, $t.Status, $t.Details)
        foreach ($o in @($t.Output)) {
            $expected = if ($o.OutputFilePath -and (Test-Path $o.OutputFilePath)) { (Get-Content $o.OutputFilePath -Raw).Trim() } else { "<no snapshot>" }
            $actual = if ($o.SerializedSource) { $o.SerializedSource.Trim() } else { ($o | ConvertTo-Json -Depth 6 -Compress) }
            foreach ($pair in @(@("expected", $expected), @("actual  ", $actual))) {
                $text = $pair[1]
                if ($text.Length -gt $MaxChars) { $text = $text.Substring(0, $MaxChars) + " ..." }
                Write-Output ("  {0}: {1}" -f $pair[0], $text)
            }
        }
    }
}
