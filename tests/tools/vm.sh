#!/usr/bin/env bash
# Run a PowerShell command in the Parallels "Windows 11" VM as the signed-in user,
# after mirroring this repo to C:\src\snowflake-semantic-views-powerbi.
#
# Usage:
#   tests/tools/vm.sh sync                      # mirror only
#   tests/tools/vm.sh run '<powershell>'        # mirror, then run in the repo copy
#   tests/tools/vm.sh exec '<powershell>'       # run without mirroring
#   tests/tools/vm.sh run-log '<powershell>'    # mirror, run with output to a VM log file, print it
#                                               # (prlctl exec can drop the output of long runs)
#   tests/tools/vm.sh pull-snapshots            # copy regenerated .pqout files back to the Mac
#
# --current-user matters: plain prlctl exec runs as SYSTEM, which can't see Z:.
set -euo pipefail

VM="${SV_VM_NAME:-Windows 11}"
SRC='Z:\Snowflake\Repos\sv-connectors\snowflake-semantic-views-powerbi'
DST='C:\src\snowflake-semantic-views-powerbi'

ps() { prlctl exec "$VM" --current-user powershell -NoProfile -ExecutionPolicy Bypass -Command "$1"; }

# prlctl exec sometimes fails with "PrlJob_GetResult: Invalid argument"; retry steps that are
# safe to repeat (mirroring, copying snapshots back, reading a log)
retry() { local n; for n in 1 2 3 4; do "$@" && return 0; sleep 3; done; return 1; }

sync() {
  # robocopy exit codes below 8 mean success. Keep test results and the PQTest credential
  # cache in the VM copy (/XD and /XF), and don't copy the Mac venv or git objects.
  ps "robocopy '$SRC' '$DST' /MIR /NFL /NDL /NJH /NJS /NP /R:1 /W:1 /XD .git .venv node_modules __pycache__ .pytest_cache .ruff_cache results output .pbi /XF *.cred.json .env *.mez *.msi | Out-Null; if (\$LASTEXITCODE -ge 8) { throw \"robocopy failed: \$LASTEXITCODE\" }; exit 0"
}

pull_snapshots() {
  ps "robocopy '$DST\tests\pqtest\queries' '$SRC\tests\pqtest\queries' *.pqout /S /NFL /NDL /NJH /NJS /NP /R:1 /W:1 | Out-Null; if (\$LASTEXITCODE -ge 8) { throw \"robocopy failed: \$LASTEXITCODE\" }; exit 0"
}

case "${1:-}" in
  sync) retry sync ;;
  run) retry sync; ps "Set-Location '$DST'; $2" ;;
  exec) ps "$2" ;;
  run-log)
    retry sync
    log="$DST\tests\pqtest\results\vm-run.log"
    ps "Set-Location '$DST'; New-Item -ItemType Directory -Force tests\pqtest\results | Out-Null; & { $2 } *> '$log'; exit 0" || true
    retry ps "Get-Content '$log'" ;;
  pull-snapshots) retry pull_snapshots ;;
  *) echo "usage: $0 {sync|run <ps>|exec <ps>|pull-snapshots}" >&2; exit 2 ;;
esac
