<#
.SYNOPSIS
Registers a Windows Task Scheduler job to run verified Anzish POS backups even when the GUI is closed.
#>
param(
    [string]$ExecutablePath = "",
    [int]$IntervalMinutes = 60,
    [string]$TaskName = "AnzishPOS_AutoBackup"
)

if (-not $ExecutablePath) {
    $distExe = Join-Path $PSScriptRoot "..\dist\AnzishPOS\AnzishPOS.exe"
    if (Test-Path $distExe) {
        $ExecutablePath = (Resolve-Path $distExe).Path
        $Arguments = "--backup-only"
    } else {
        $mainPy = (Resolve-Path (Join-Path $PSScriptRoot "..\main.py")).Path
        $ExecutablePath = (Get-Command python).Source
        $Arguments = "`"$mainPy`" --backup-only"
    }
} else {
    $Arguments = "--backup-only"
}

$action = New-ScheduledTaskAction -Execute $ExecutablePath -Argument $Arguments
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(5) `
    -RepetitionInterval (New-TimeSpan -Minutes $IntervalMinutes) `
    -RepetitionDuration (New-TimeSpan -Days 3650)

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $action `
    -Trigger $trigger `
    -Description "Automatic verified SQLite backup for Anzish Shopping Center POS" `
    -Force

Write-Host "Registered scheduled backup task '$TaskName' every $IntervalMinutes minute(s)."
