param([ValidateSet('replay','elearning')][string]$Job)
$ErrorActionPreference = 'Stop'
$OutputEncoding = [System.Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding = $OutputEncoding
$project = Split-Path $PSScriptRoot -Parent
$python = Join-Path $project '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Project Python not found.' }
$env:ICOURSE_DATA_DIR = Join-Path $env:LOCALAPPDATA 'iCourse'
$runtime = Join-Path $env:ICOURSE_DATA_DIR $(if ($Job -eq 'replay') { 'rog' } else { 'elearning' })
New-Item -ItemType Directory -Force -Path $runtime | Out-Null
$log = Join-Path $runtime 'worker.log'
if ((Test-Path -LiteralPath $log) -and (Get-Item -LiteralPath $log).Length -gt 5MB) {
    Move-Item -LiteralPath $log -Destination ($log + '.previous') -Force
}
Set-Location -LiteralPath $project
# PowerShell 5.1 treats native stderr as ErrorRecords. Keep native exit status
# authoritative so harmless warnings do not stop a successful archive run.
$ErrorActionPreference = 'Continue'
if ($Job -eq 'replay') {
    & $python -X utf8 -u (Join-Path $project 'replay_library.py') download *>> $log
} else {
    & $python -X utf8 -u (Join-Path $project 'elearning_sync.py') sync *>> $log
}
$result = $LASTEXITCODE
exit $result
