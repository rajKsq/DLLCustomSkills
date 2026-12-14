<#
.SYNOPSIS
  Export tracked BizTalk messages (bodies + context) for a time window, as raw material for replay cases.

.DESCRIPTION
  Read-only. Finds tracked message instances in BizTalkDTADb for the window (and ports, if given), then reads
  each body and its context through the supported API: Microsoft.BizTalk.Operations.BizTalkOperations.GetTrackedMessage.

  OUTPUT IS RAW. If it comes from production it contains personal data: keep it inside the client network and
  run `bt2node mask` before anything leaves (see the capture-traffic skill).

  Tracking must have been switched on for the ports (message bodies) before the window, and the export must run
  before the DTA purge job removes the data.

  Writes:
    <OutDir>\index.json                    one entry per message (time, direction, port, adapter, url, ids, files)
    <OutDir>\msg\<messageId>.body          body part as stored (original bytes)
    <OutDir>\msg\<messageId>.context.json  all context properties (name, namespace, value)

.EXAMPLE
  .\Export-BtTracked.ps1 -SqlServer BTSSQL01 -From '2026-12-14 09:00' -To '2026-12-14 10:00' -Port RP_Orders,SP_SAP_Order -OutDir D:\capture\orders
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory)] [string] $SqlServer,
  [string] $TrackingDb = 'BizTalkDTADb',
  [Parameter(Mandatory)] [datetime] $From,
  [Parameter(Mandatory)] [datetime] $To,
  [string[]] $Port,
  [Parameter(Mandatory)] [string] $OutDir,
  [int] $MaxMessages = 5000,
  [string] $MgmtServer,
  [string] $MgmtDb = 'BizTalkMgmtDb'
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Data

function Invoke-Sql([string] $sql, [hashtable] $params) {
  $cn = New-Object System.Data.SqlClient.SqlConnection "Server=$SqlServer;Database=$TrackingDb;Integrated Security=SSPI;Application Name=bt2node-capture"
  $cn.Open()
  try {
    $cmd = $cn.CreateCommand(); $cmd.CommandText = $sql; $cmd.CommandTimeout = 300
    foreach ($k in $params.Keys) { [void]$cmd.Parameters.AddWithValue($k, $params[$k]) }
    $t = New-Object System.Data.DataTable
    $t.Load($cmd.ExecuteReader())
    return ,$t
  } finally { $cn.Close() }
}

# 1. Check the view has the columns we rely on (they can differ between versions).
$cols = (Invoke-Sql 'SELECT TOP 0 * FROM dbo.dtav_MessageFacts WITH (NOLOCK)' @{}).Columns | ForEach-Object { $_.ColumnName }
$want = @{
  id = 'MessageInstance/InstanceID'; ts = 'Event/Timestamp'; port = 'Event/Port'; dir = 'Event/Direction'
  svc = 'ServiceInstance/InstanceID'; act = 'ServiceInstance/ActivityID'; adapter = 'Event/Adapter'; url = 'Event/URL'; schema = 'MessageInstance/SchemaName'
}
$missing = @('id', 'ts', 'port', 'dir') | Where-Object { $cols -notcontains $want[$_] }
if ($missing) {
  Write-Host "dtav_MessageFacts on this group has these columns:`n  $($cols -join "`n  ")"
  throw "Expected columns not found: $($missing | ForEach-Object { $want[$_] }). Adjust the column names at the top of this script for this BizTalk version."
}
$sel = ($want.GetEnumerator() | Where-Object { $cols -contains $_.Value } | ForEach-Object { "[$($_.Value)] AS [$($_.Key)]" }) -join ', '
$where = "[$($want.ts)] >= @from AND [$($want.ts)] < @to"
$params = @{ '@from' = $From; '@to' = $To }
if ($Port) {
  $names = for ($i = 0; $i -lt $Port.Count; $i++) { "@p$i" }
  for ($i = 0; $i -lt $Port.Count; $i++) { $params["@p$i"] = $Port[$i] }
  $where += " AND [$($want.port)] IN ($($names -join ','))"
}
$rows = Invoke-Sql "SELECT TOP ($MaxMessages) $sel FROM dbo.dtav_MessageFacts WITH (NOLOCK) WHERE $where ORDER BY [$($want.ts)]" $params
Write-Host "$($rows.Rows.Count) tracked message event(s) in the window"
if ($rows.Rows.Count -ge $MaxMessages) { Write-Warning "Hit -MaxMessages $MaxMessages; narrow the window or ports, or raise the limit." }

# 2. Read bodies and context through the Operations API.
[void][Reflection.Assembly]::LoadWithPartialName('Microsoft.BizTalk.Operations')
if ($MgmtServer) { $ops = New-Object Microsoft.BizTalk.Operations.BizTalkOperations($MgmtServer, $MgmtDb) } else { $ops = New-Object Microsoft.BizTalk.Operations.BizTalkOperations }
$dta = New-Object Microsoft.BizTalk.Operations.TrackingDatabase($SqlServer, $TrackingDb)

$msgDir = Join-Path $OutDir 'msg'
New-Item -ItemType Directory -Force -Path $msgDir | Out-Null
$index = New-Object System.Collections.ArrayList
$seen = @{}
foreach ($r in $rows.Rows) {
  $id = [string]$r['id']
  $entry = [ordered]@{
    messageId = $id
    timestamp = ([datetime]$r['ts']).ToString('o')
    direction = [string]$r['dir']
    port = [string]$r['port']
    adapter = if ($rows.Columns.Contains('adapter')) { [string]$r['adapter'] } else { $null }
    url = if ($rows.Columns.Contains('url')) { [string]$r['url'] } else { $null }
    schema = if ($rows.Columns.Contains('schema')) { [string]$r['schema'] } else { $null }
    serviceInstance = if ($rows.Columns.Contains('svc')) { [string]$r['svc'] } else { $null }
    activityId = if ($rows.Columns.Contains('act')) { [string]$r['act'] } else { $null }
  }
  if (-not $seen.ContainsKey($id)) {
    $seen[$id] = $true
    try {
      $msg = $ops.GetTrackedMessage([guid]$id, $dta)
      $bodyFile = Join-Path $msgDir "$id.body"
      $stream = $msg.BodyPart.GetOriginalDataStream()
      $fs = [IO.File]::Create($bodyFile); try { $stream.CopyTo($fs) } finally { $fs.Close(); $stream.Dispose() }
      $ctx = @()
      for ($i = 0; $i -lt $msg.Context.CountProperties; $i++) {
        $n = ''; $ns = ''
        $v = $msg.Context.ReadAt($i, [ref]$n, [ref]$ns)
        $ctx += [pscustomobject]@{ name = $n; ns = $ns; value = [string]$v; promoted = $msg.Context.IsPromoted($n, $ns) }
      }
      $ctx | ConvertTo-Json -Depth 3 | Set-Content -Path (Join-Path $msgDir "$id.context.json") -Encoding UTF8
      $entry.body = "msg/$id.body"
      $entry.context = "msg/$id.context.json"
      $ic = $ctx | Where-Object { $_.name -eq 'InterchangeID' } | Select-Object -First 1
      if ($ic) { $entry.interchangeId = $ic.value }
      $fn = $ctx | Where-Object { $_.name -in @('ReceivedFileName', 'FileName') } | Select-Object -First 1
      if ($fn) { $entry.fileName = $fn.value }
    } catch {
      $entry.error = "body not readable: $($_.Exception.Message)"
    }
  } else { $entry.body = "msg/$id.body"; $entry.context = "msg/$id.context.json" }
  [void]$index.Add([pscustomobject]$entry)
}

[ordered]@{ exportedAt = (Get-Date).ToString('o'); from = $From.ToString('o'); to = $To.ToString('o'); ports = $Port; sqlServer = $SqlServer; raw = $true; messages = $index } |
  ConvertTo-Json -Depth 5 | Set-Content -Path (Join-Path $OutDir 'index.json') -Encoding UTF8
$errs = @($index | Where-Object { $_.error }).Count
Write-Host "Wrote $($index.Count) message event(s), $($seen.Count) distinct message(s) to $OutDir ($errs unreadable)."
Write-Host "Next: node tools/bt2node/bin/bt2node.mjs cases-from-capture $OutDir --interface <dir>   (mask first if this is production data)"
