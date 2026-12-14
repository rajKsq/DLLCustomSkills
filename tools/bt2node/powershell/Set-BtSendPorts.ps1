<#
.SYNOPSIS
  Point BizTalk send ports at the bt2node mock (address only), lower retry intervals for replay, and restore them exactly.

.DESCRIPTION
  CHANGES A BIZTALK GROUP. Use only on a non-production group, with the owner's agreement, in an agreed window.
  - Snapshots each port's current address and retry settings to a JSON file before changing anything.
  - Changes the ADDRESS only (the adapter stays the same), so handlers, pipelines and credentials stay as they are.
  - -Restore puts back exactly the snapshotted values. It does not re-import bindings.
  Supports -WhatIf. ExplorerOM is 32-bit on many installs: if it fails to load, run from "Windows PowerShell (x86)".

.EXAMPLE
  # map.json: { "SP_SAP_Order": "http://runner01:8099/sap/orders", "SP_Credit_Check": "http://runner01:8099/credit/" }
  .\Set-BtSendPorts.ps1 -SqlServer BTSSQL-NP -Map .\map.json -Snapshot .\ports-before.json -RetryIntervalMinutes 1 -WhatIf
  .\Set-BtSendPorts.ps1 -SqlServer BTSSQL-NP -Map .\map.json -Snapshot .\ports-before.json -RetryIntervalMinutes 1
  .\Set-BtSendPorts.ps1 -SqlServer BTSSQL-NP -Restore -Snapshot .\ports-before.json
#>
[CmdletBinding(SupportsShouldProcess, ConfirmImpact = 'High')]
param(
  [Parameter(Mandatory)] [string] $SqlServer,
  [string] $MgmtDb = 'BizTalkMgmtDb',
  [string] $Map,
  [Parameter(Mandatory)] [string] $Snapshot,
  [int] $RetryIntervalMinutes,
  [switch] $Restore
)

$ErrorActionPreference = 'Stop'
[void][Reflection.Assembly]::LoadWithPartialName('Microsoft.BizTalk.ExplorerOM')
$cat = New-Object Microsoft.BizTalk.ExplorerOM.BtsCatalogExplorer
$cat.ConnectionString = "Server=$SqlServer;Database=$MgmtDb;Integrated Security=SSPI"

try {
  if ($Restore) {
    if (-not (Test-Path $Snapshot)) { throw "Snapshot $Snapshot not found." }
    $snap = Get-Content $Snapshot -Raw | ConvertFrom-Json
    foreach ($p in $snap.ports) {
      $sp = $cat.SendPorts[$p.name]
      if (-not $sp) { Write-Warning "send port $($p.name) not found; skipped"; continue }
      if ($PSCmdlet.ShouldProcess($p.name, "restore address to $($p.address), retry $($p.retryCount)x$($p.retryInterval)min")) {
        $sp.PrimaryTransport.Address = $p.address
        $sp.PrimaryTransport.RetryCount = [int]$p.retryCount
        $sp.PrimaryTransport.RetryInterval = [int]$p.retryInterval
      }
    }
    if (-not $WhatIfPreference) { $cat.SaveChanges(); Write-Host "Restored $(@($snap.ports).Count) send port(s) from $Snapshot." }
    return
  }

  if (-not $Map) { throw 'Give -Map (JSON: send port name -> mock address), or -Restore.' }
  $map = Get-Content $Map -Raw | ConvertFrom-Json
  $names = $map.PSObject.Properties.Name
  if (Test-Path $Snapshot) { throw "Snapshot $Snapshot already exists. Restore first, or choose another file, so the original values are never overwritten." }

  $snap = @()
  foreach ($n in $names) {
    $sp = $cat.SendPorts[$n]
    if (-not $sp) { throw "Send port '$n' not found in $MgmtDb on $SqlServer." }
    if (-not $sp.IsDynamic -and -not $sp.PrimaryTransport) { throw "Send port '$n' has no primary transport." }
    if ($sp.IsDynamic) { throw "Send port '$n' is dynamic: its address comes from the orchestration or context. Use a proxy or the configuration that holds the address instead (see tools/bt2node/docs/biztalk-facts.md)." }
    $snap += [pscustomobject]@{ name = $n; address = $sp.PrimaryTransport.Address; adapter = $sp.PrimaryTransport.TransportType.Name; retryCount = $sp.PrimaryTransport.RetryCount; retryInterval = $sp.PrimaryTransport.RetryInterval }
  }
  if (-not $WhatIfPreference) {
    [ordered]@{ takenAt = (Get-Date).ToString('o'); sqlServer = $SqlServer; mgmtDb = $MgmtDb; ports = $snap } | ConvertTo-Json -Depth 4 | Set-Content -Path $Snapshot -Encoding UTF8
  }

  foreach ($n in $names) {
    $sp = $cat.SendPorts[$n]
    $to = $map.$n
    $msg = "address -> $to" + $(if ($RetryIntervalMinutes) { ", retry interval -> $RetryIntervalMinutes min" } else { '' })
    if ($PSCmdlet.ShouldProcess($n, $msg)) {
      $sp.PrimaryTransport.Address = $to
      if ($RetryIntervalMinutes) { $sp.PrimaryTransport.RetryInterval = $RetryIntervalMinutes }
    }
  }
  if (-not $WhatIfPreference) { $cat.SaveChanges(); Write-Host "Changed $($names.Count) send port(s). Original values saved in $Snapshot. Restore with -Restore -Snapshot $Snapshot." }
} catch {
  $cat.DiscardChanges()
  throw
}
