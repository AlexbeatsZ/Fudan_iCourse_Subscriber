$ErrorActionPreference = 'Stop'
$project = Split-Path $PSScriptRoot -Parent
$runtime = Join-Path $env:LOCALAPPDATA 'iCourse'
$replay = Get-Content -LiteralPath (Join-Path $runtime 'rog\settings.json') -Encoding UTF8 -Raw | ConvertFrom-Json
$materials = Get-Content -LiteralPath (Join-Path $runtime 'elearning\settings.json') -Encoding UTF8 -Raw | ConvertFrom-Json
foreach ($path in @($replay.destination, $replay.fallback, $materials.destination)) {
    if (-not [IO.Path]::IsPathRooted($path) -or $path.StartsWith('\\')) { throw 'OMEN archive tasks require local absolute storage paths.' }
}
$who = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-ScheduledTaskPrincipal -UserId $who -LogonType Interactive -RunLevel Limited
$options = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 12) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 15)
$logon = New-ScheduledTaskTrigger -AtLogOn -User $who
$logon.Delay = 'PT1M'
$hourly = New-ScheduledTaskTrigger -Once -At ((Get-Date).AddMinutes(5)) -RepetitionInterval (New-TimeSpan -Hours 1)
$materialTriggers = @($logon)
foreach ($time in $materials.times) {
    if ($time -notmatch '^(?:[01]\d|2[0-3]):[0-5]\d$') { throw 'Invalid eLearning poll time.' }
    $materialTriggers += New-ScheduledTaskTrigger -Daily -At $time
}
foreach ($job in @('replay', 'elearning')) {
    $name = if ($job -eq 'replay') { 'iCourse Download' } else { 'eLearning Sync' }
    $triggers = if ($job -eq 'replay') { @($logon, $hourly) } else { $materialTriggers }
    $action = New-ScheduledTaskAction -Execute 'wscript.exe' -Argument ('"' + (Join-Path $PSScriptRoot 'run-archive.vbs') + '" ' + $job) -WorkingDirectory $project
    Register-ScheduledTask -TaskName $name -Action $action -Trigger $triggers -Principal $principal -Settings $options -Force | Out-Null
}
Write-Output 'Installed local archive workers. Existing player and drive tasks were not modified.'
