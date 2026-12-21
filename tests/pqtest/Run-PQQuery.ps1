# Runs individual .query.pq files with PQTest run-test and prints one status line each,
# for ad-hoc checks (folding probes, scratch queries) outside the snapshot suite.
#
# Usage:
#   powershell -File tests/pqtest/Run-PQQuery.ps1 -Path tests\pqtest\scratch [-FailOnFoldingFailure] [-Full]

param(
    [Parameter(Mandatory = $true)][string]$Path,
    [switch]$FailOnFoldingFailure,
    [switch]$Full
)

$ErrorActionPreference = "Stop"
$pq = & (Join-Path $PSScriptRoot "Install-PQTools.ps1") 6>$null
$mez = Join-Path $PSScriptRoot "..\..\connector\SnowflakeSemanticViews.mez"

foreach ($file in Get-ChildItem $Path -Filter "*.query.pq") {
    $pqArgs = @("run-test", "-e", $mez, "-q", $file.FullName)
    if ($FailOnFoldingFailure) { $pqArgs += "-foff" }
    $raw = & $pq @pqArgs | Out-String
    if ($Full) { Write-Output "=== $($file.Name)"; Write-Output $raw; continue }
    $result = @($raw | ConvertFrom-Json)[0]
    $detail = if ($result.Error) { $result.Error.Message } else { ($result.Output | ConvertTo-Json -Depth 4 -Compress) }
    if ($detail.Length -gt 400) { $detail = $detail.Substring(0, 400) + " ..." }
    Write-Output ("{0}: {1} {2}" -f $file.Name, $result.Status, $detail)
}
