<#
.SYNOPSIS
  Collect a health snapshot of a BizTalk group for the health report: instances by state, suspended errors,
  database sizes, SQL Agent job status, recent BizTalk errors in the event log, and (optionally) a BHM run.

.DESCRIPTION
  Read-only. Writes <OutDir>\health.json and <OutDir>\health.md.
  BizTalk Health Monitor: pass -BhmPath to BHMCollect.exe to run it as well (its own output folder is noted in
  health.json; check `BHMCollect.exe /?` on site for switches).

.EXAMPLE
  .\Get-BtHealth.ps1 -SqlServer BTSSQL01 -OutDir D:\bt2node\health
  .\Get-BtHealth.ps1 -SqlServer BTSSQL01 -OutDir D:\bt2node\health -BhmPath 'C:\Tools\BHM\BHMCollect.exe'
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory)] [string] $SqlServer,
  [Parameter(Mandatory)] [string] $OutDir,
  [string] $MsgBoxDb = 'BizTalkMsgBoxDb',
  [string] $TrackingDb = 'BizTalkDTADb',
  [string] $MgmtDb = 'BizTalkMgmtDb',
  [string] $BhmPath,
  [int] $EventDays = 30
)

$ErrorActionPreference = 'Continue'
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$h = [ordered]@{ collectedAt = (Get-Date).ToString('o'); sqlServer = $SqlServer }

function Q([string] $db, [string] $sql) {
  try {
    $cn = New-Object System.Data.SqlClient.SqlConnection "Server=$SqlServer;Database=$db;Integrated Security=SSPI;Application Name=bt2node-health"
    $cn.Open(); $cmd = $cn.CreateCommand(); $cmd.CommandText = $sql; $cmd.CommandTimeout = 120
    $t = New-Object System.Data.DataTable; $t.Load($cmd.ExecuteReader()); $cn.Close()
    return @($t.Rows | ForEach-Object { $row = $_; $o = [ordered]@{}; foreach ($c in $t.Columns) { $o[$c.ColumnName] = $row[$c] }; [pscustomobject]$o })
  } catch { return @([pscustomobject]@{ error = $_.Exception.Message }) }
}

# instances (WMI)
try {
  $inst = Get-WmiObject -Namespace 'root\MicrosoftBizTalkServer' -Class MSBTS_ServiceInstance
  $names = @{ 1 = 'ready'; 2 = 'active'; 4 = 'suspended-resumable'; 8 = 'dehydrated'; 16 = 'completed-discarded'; 32 = 'suspended'; 64 = 'breakpoint' }
  $h.instancesByState = $inst | Group-Object ServiceStatus | ForEach-Object { [pscustomobject]@{ state = $names[[int]$_.Name]; count = $_.Count } }
  $h.suspendedByError = $inst | Where-Object { $_.ServiceStatus -in 4, 32 } | Group-Object ServiceName, ErrorId | Sort-Object Count -Descending | Select-Object -First 50 | ForEach-Object {
    $f = $_.Group | Select-Object -First 1
    [pscustomobject]@{ count = $_.Count; service = $f.ServiceName; errorId = $f.ErrorId; error = ("$($f.ErrorDescription)" -replace '\s+', ' ').Substring(0, [Math]::Min(300, "$($f.ErrorDescription)".Length))
      oldest = ($_.Group | ForEach-Object { if ($_.SuspendTime) { [Management.ManagementDateTimeConverter]::ToDateTime($_.SuspendTime) } } | Sort-Object | Select-Object -First 1) }
  }
} catch { $h.instancesError = $_.Exception.Message }

# database sizes
$sizeSql = "SELECT DB_NAME() AS db, SUM(CAST(size AS bigint))*8/1024 AS sizeMB FROM sys.database_files"
$h.databases = @($MsgBoxDb, $TrackingDb, $MgmtDb) | ForEach-Object { Q $_ $sizeSql }

# SQL Agent jobs that keep BizTalk healthy
$h.sqlAgentJobs = Q 'msdb' @"
SELECT j.name, j.enabled, h.run_status AS lastRunStatus, h.run_date AS lastRunDate
FROM msdb.dbo.sysjobs j
OUTER APPLY (SELECT TOP 1 run_status, run_date FROM msdb.dbo.sysjobhistory x WHERE x.job_id = j.job_id AND x.step_id = 0 ORDER BY x.instance_id DESC) h
WHERE j.name LIKE '%BizTalk%' OR j.name LIKE 'DTA%' OR j.name LIKE 'MessageBox%' OR j.name LIKE 'TrackedMessages_Copy%' OR j.name LIKE 'Backup BizTalk%' OR j.name LIKE 'Operations_%' OR j.name LIKE 'PurgeSubscriptions%' OR j.name LIKE 'Rules_Database%' OR j.name LIKE 'CleanupBTFExpiredEntriesJob%' OR j.name LIKE 'Monitor BizTalk Server%'
"@

# recent BizTalk errors in the event log (this machine)
try {
  $since = (Get-Date).AddDays(-$EventDays)
  $ev = Get-WinEvent -FilterHashtable @{ LogName = 'Application'; Level = 2; StartTime = $since } -ErrorAction Stop | Where-Object { $_.ProviderName -like 'BizTalk*' -or $_.ProviderName -like 'XLANG*' }
  $h.eventErrorsByWeek = $ev | Group-Object { (Get-Date $_.TimeCreated -UFormat '%Y-W%V') } | Sort-Object Name | ForEach-Object { [pscustomobject]@{ week = $_.Name; errors = $_.Count } }
  $h.eventTopErrors = $ev | Group-Object { ($_.Message -split "`n")[0].Trim() } | Sort-Object Count -Descending | Select-Object -First 20 | ForEach-Object { [pscustomobject]@{ count = $_.Count; message = $_.Name.Substring(0, [Math]::Min(200, $_.Name.Length)) } }
} catch { $h.eventLogError = $_.Exception.Message }

# BizTalk Health Monitor
if ($BhmPath) {
  if (Test-Path $BhmPath) {
    Push-Location $OutDir
    try { & $BhmPath | Out-Null; $h.bhm = (Get-ChildItem $OutDir -Directory -Filter 'MBVOutput*' | Sort-Object LastWriteTime -Descending | Select-Object -First 1).FullName } catch { $h.bhmError = $_.Exception.Message } finally { Pop-Location }
  } else { $h.bhmError = "BHMCollect.exe not found at $BhmPath" }
}

$h | ConvertTo-Json -Depth 5 | Set-Content -Path (Join-Path $OutDir 'health.json') -Encoding UTF8
$md = @("# BizTalk health snapshot", "", "Collected $($h.collectedAt) from $SqlServer.", "", "## Instances by state", "")
$md += ($h.instancesByState | ForEach-Object { "- $($_.state): $($_.count)" })
$md += @("", "## Suspended, by service and error (top 50)", "", "| Count | Service | Error | Oldest |", "|---|---|---|---|")
$md += ($h.suspendedByError | ForEach-Object { "| $($_.count) | $($_.service) | $($_.error -replace '\|', '/') | $($_.oldest) |" })
$md += @("", "## Database sizes (MB)", "")
$md += ($h.databases | ForEach-Object { "- $($_.db): $($_.sizeMB)$($_.error)" })
$md += @("", "## SQL Agent jobs", "", "| Job | Enabled | Last run status (1 = ok) | Last run date |", "|---|---|---|---|")
$md += ($h.sqlAgentJobs | ForEach-Object { "| $($_.name) | $($_.enabled) | $($_.lastRunStatus) | $($_.lastRunDate) |" })
$md += @("", "## BizTalk errors in the event log by week", "")
$md += ($h.eventErrorsByWeek | ForEach-Object { "- $($_.week): $($_.errors)" })
if ($h.bhm) { $md += @("", "BizTalk Health Monitor output: $($h.bhm)") }
$md -join "`n" | Set-Content -Path (Join-Path $OutDir 'health.md') -Encoding UTF8
Write-Host "Wrote health.json and health.md to $OutDir"
