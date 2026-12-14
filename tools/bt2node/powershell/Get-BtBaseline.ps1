<#
.SYNOPSIS
  Volume, response-time and error baselines per port and per orchestration, from the BizTalk tracking database.

.DESCRIPTION
  Read-only. Uses event tracking (message events and service instances), which is usually on even when message
  body tracking is off. For a period that should include a month-end (and a year-end if you can):
   - messages per day (average, maximum) and the peak hour, per port and direction
   - service instance duration p50 / p95 / max per service (orchestrations and messaging instances)
   - instance counts by final state per service, as the error baseline
  Writes <OutDir>\baseline.json and <OutDir>\baseline.md (copy the relevant rows into each interface's baseline.md).

  View and column names differ between BizTalk versions. The script checks them first and, if they differ, lists
  what exists so you can adjust the names at the top of the script.

.EXAMPLE
  .\Get-BtBaseline.ps1 -SqlServer BTSSQL01 -From '2026-10-01' -To '2026-12-01' -OutDir D:\bt2node\baseline
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory)] [string] $SqlServer,
  [string] $TrackingDb = 'BizTalkDTADb',
  [Parameter(Mandatory)] [datetime] $From,
  [Parameter(Mandatory)] [datetime] $To,
  [Parameter(Mandatory)] [string] $OutDir,
  [string[]] $Port,
  [string[]] $Service
)

$ErrorActionPreference = 'Stop'
# Expected names: adjust here if your version differs.
$msgView = 'dbo.dtav_MessageFacts';  $mc = @{ ts = 'Event/Timestamp'; port = 'Event/Port'; dir = 'Event/Direction' }
$svcView = 'dbo.dtav_ServiceFacts';  $sc = @{ name = 'Service/Name'; start = 'ServiceInstance/StartTime'; end = 'ServiceInstance/EndTime'; state = 'ServiceInstance/State' }

function Q([string] $sql, [hashtable] $p = @{}) {
  $cn = New-Object System.Data.SqlClient.SqlConnection "Server=$SqlServer;Database=$TrackingDb;Integrated Security=SSPI;Application Name=bt2node-baseline"
  $cn.Open()
  try { $cmd = $cn.CreateCommand(); $cmd.CommandText = $sql; $cmd.CommandTimeout = 600
        foreach ($k in $p.Keys) { [void]$cmd.Parameters.AddWithValue($k, $p[$k]) }
        $t = New-Object System.Data.DataTable; $t.Load($cmd.ExecuteReader()); return ,$t }
  finally { $cn.Close() }
}
function Need([string] $view, [hashtable] $cols) {
  $have = (Q "SELECT TOP 0 * FROM $view WITH (NOLOCK)").Columns | ForEach-Object { $_.ColumnName }
  $miss = $cols.Values | Where-Object { $have -notcontains $_ }
  if ($miss) { Write-Host "$view has these columns:`n  $($have -join "`n  ")"; throw "Columns not found in ${view}: $($miss -join ', '). Adjust the names at the top of this script." }
}
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$p = @{ '@from' = $From; '@to' = $To }

# 1. volumes per port and direction, per day and peak hour
Need $msgView $mc
$portFilter = ''
if ($Port) { $portFilter = " AND [$($mc.port)] IN (" + (($Port | ForEach-Object -Begin { $i = 0 } -Process { $p["@p$i"] = $_; "@p$i"; $i++ }) -join ',') + ')' }
$daily = Q @"
SELECT [$($mc.port)] AS port, [$($mc.dir)] AS dir, CAST([$($mc.ts)] AS date) AS d, COUNT(*) AS n
FROM $msgView WITH (NOLOCK) WHERE [$($mc.ts)] >= @from AND [$($mc.ts)] < @to $portFilter
GROUP BY [$($mc.port)], [$($mc.dir)], CAST([$($mc.ts)] AS date)
"@ $p
$hourly = Q @"
SELECT [$($mc.port)] AS port, [$($mc.dir)] AS dir, DATEADD(hour, DATEDIFF(hour, 0, [$($mc.ts)]), 0) AS h, COUNT(*) AS n
FROM $msgView WITH (NOLOCK) WHERE [$($mc.ts)] >= @from AND [$($mc.ts)] < @to $portFilter
GROUP BY [$($mc.port)], [$($mc.dir)], DATEADD(hour, DATEDIFF(hour, 0, [$($mc.ts)]), 0)
"@ $p
$volumes = $daily.Rows | Group-Object { "$($_.port)|$($_.dir)" } | ForEach-Object {
  $k = $_.Name.Split('|'); $n = $_.Group | ForEach-Object { [int]$_.n }
  $peakRow = $hourly.Rows | Where-Object { $_.port -eq $k[0] -and "$($_.dir)" -eq $k[1] } | Sort-Object { [int]$_.n } -Descending | Select-Object -First 1
  [pscustomobject]@{ port = $k[0]; direction = $k[1]; days = $n.Count; total = ($n | Measure-Object -Sum).Sum; perDayAvg = [math]::Round(($n | Measure-Object -Average).Average, 1); perDayMax = ($n | Measure-Object -Maximum).Maximum; peakHour = if ($peakRow) { "$($peakRow.h) ($($peakRow.n))" } else { '' } }
}

# 2. durations and states per service
$durations = @(); $states = @()
try {
  Need $svcView $sc
  $svcFilter = ''
  if ($Service) { $svcFilter = " AND (" + (($Service | ForEach-Object -Begin { $j = 0 } -Process { $p["@s$j"] = $_.Replace('*', '%'); "[$($sc.name)] LIKE @s$j"; $j++ }) -join ' OR ') + ')' }
  $rows = Q @"
SELECT [$($sc.name)] AS svc, DATEDIFF(millisecond, [$($sc.start)], [$($sc.end)]) AS ms, [$($sc.state)] AS st
FROM $svcView WITH (NOLOCK) WHERE [$($sc.start)] >= @from AND [$($sc.start)] < @to $svcFilter
"@ $p
  $durations = $rows.Rows | Where-Object { $_.ms -isnot [DBNull] } | Group-Object svc | ForEach-Object {
    $v = @($_.Group | ForEach-Object { [double]$_.ms } | Sort-Object)
    $pct = { param($q) $v[[math]::Min($v.Count - 1, [math]::Floor($q * ($v.Count - 1)))] }
    [pscustomobject]@{ service = $_.Name; instances = $v.Count; p50ms = & $pct 0.5; p95ms = & $pct 0.95; maxMs = $v[-1] }
  }
  $states = $rows.Rows | Group-Object svc, st | ForEach-Object { $f = $_.Group[0]; [pscustomobject]@{ service = $f.svc; state = "$($f.st)"; count = $_.Count } }
} catch { Write-Warning "Service durations skipped: $($_.Exception.Message)" }

[ordered]@{ from = $From.ToString('o'); to = $To.ToString('o'); sqlServer = $SqlServer; volumes = $volumes; durations = $durations; states = $states } |
  ConvertTo-Json -Depth 4 | Set-Content -Path (Join-Path $OutDir 'baseline.json') -Encoding UTF8
$md = @("# BizTalk baseline", "", "Period: $($From.ToString('yyyy-MM-dd')) to $($To.ToString('yyyy-MM-dd')) (tracking data on $SqlServer).", "",
  "## Volumes per port", "", "| Port | Direction | Per day (avg) | Per day (max) | Peak hour | Total |", "|---|---|---:|---:|---|---:|")
$md += $volumes | Sort-Object total -Descending | ForEach-Object { "| $($_.port) | $($_.direction) | $($_.perDayAvg) | $($_.perDayMax) | $($_.peakHour) | $($_.total) |" }
$md += @("", "## Durations per service", "", "| Service | Instances | p50 (ms) | p95 (ms) | Max (ms) |", "|---|---:|---:|---:|---:|")
$md += $durations | Sort-Object instances -Descending | ForEach-Object { "| $($_.service) | $($_.instances) | $($_.p50ms) | $($_.p95ms) | $($_.maxMs) |" }
$md += @("", "## Final states per service (error baseline)", "", "| Service | State | Count |", "|---|---|---:|")
$md += $states | Sort-Object service, state | ForEach-Object { "| $($_.service) | $($_.state) | $($_.count) |" }
$md -join "`n" | Set-Content -Path (Join-Path $OutDir 'baseline.md') -Encoding UTF8
Write-Host "Wrote baseline.json and baseline.md to $OutDir"
