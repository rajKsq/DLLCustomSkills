<#
.SYNOPSIS
  Report (and optionally terminate) BizTalk service instances: suspended, dehydrated, active.

.DESCRIPTION
  Uses WMI (root\MicrosoftBizTalkServer, MSBTS_ServiceInstance).
  - -Service: wildcard(s) on the service name (orchestration full name, or port name for messaging instances).
  - Default: read-only summary grouped by service and error.
  - -Since: only instances activated after a time; with -AsOutcome prints one JSON line for `bt2node replay`'s
    outcomeCommand: {"status":"suspended","detail":"..."} or {"status":"completed"}.
  - -Terminate: terminates the matching instances (non-production only; supports -WhatIf). Use between replay cases
    so leftovers don't pollute the next case.

  ServiceStatus: 1 ready to run, 2 active, 4 suspended (resumable), 8 dehydrated, 16 completed with discarded messages,
  32 suspended (not resumable), 64 in breakpoint.

.EXAMPLE
  .\Get-BtInstances.ps1 -Service 'Contoso.Orders.*'
  .\Get-BtInstances.ps1 -Service 'Contoso.Orders.*','SP_SAP_Order' -Since '2026-12-14T10:00:00' -AsOutcome
  .\Get-BtInstances.ps1 -Service 'Contoso.Orders.*' -Terminate -WhatIf
#>
[CmdletBinding(SupportsShouldProcess, ConfirmImpact = 'High')]
param(
  [string[]] $Service,
  [datetime] $Since,
  [int[]] $Status = @(2, 4, 8, 32),
  [switch] $AsOutcome,
  [switch] $Terminate,
  [string] $ComputerName = '.'
)

$ErrorActionPreference = 'Stop'
$filter = '(' + (($Status | ForEach-Object { "ServiceStatus = $_" }) -join ' OR ') + ')'
$all = Get-WmiObject -Namespace 'root\MicrosoftBizTalkServer' -Class MSBTS_ServiceInstance -ComputerName $ComputerName -Filter $filter
$items = foreach ($i in $all) {
  $activated = if ($i.ActivationTime) { [Management.ManagementDateTimeConverter]::ToDateTime($i.ActivationTime) } else { $null }
  if ($Since -and $activated -and $activated -lt $Since) { continue }
  if ($Service -and -not ($Service | Where-Object { $i.ServiceName -like $_ })) { continue }
  [pscustomobject]@{
    id = $i.InstanceID; service = $i.ServiceName; class = @{ 1 = 'orchestration'; 2 = 'tracking'; 4 = 'messaging'; 8 = 'msmq'; 16 = 'other'; 32 = 'isolated'; 64 = 'routing failure' }[[int]$i.ServiceClass]
    status = @{ 1 = 'ready'; 2 = 'active'; 4 = 'suspended-resumable'; 8 = 'dehydrated'; 16 = 'completed-discarded'; 32 = 'suspended'; 64 = 'breakpoint' }[[int]$i.ServiceStatus]
    activated = $activated; errorId = $i.ErrorId; error = $i.ErrorDescription; host = $i.HostName; wmi = $i
  }
}
$items = @($items)

if ($Terminate) {
  foreach ($x in $items) {
    if ($PSCmdlet.ShouldProcess("$($x.service) $($x.id) [$($x.status)]", 'terminate')) { [void]$x.wmi.InvokeMethod('Terminate', $null) }
  }
  Write-Host "Terminated $($items.Count) instance(s)$(if ($WhatIfPreference) { ' (WhatIf)' })."
  return
}

if ($AsOutcome) {
  $susp = $items | Where-Object { $_.status -like 'suspended*' } | Sort-Object activated -Descending | Select-Object -First 1
  if ($susp) { @{ status = 'suspended'; detail = ("$($susp.service): $($susp.error)" -replace '\s+', ' ').Substring(0, [Math]::Min(400, ("$($susp.service): $($susp.error)").Length)) } | ConvertTo-Json -Compress }
  elseif ($items | Where-Object { $_.status -in 'active', 'dehydrated', 'ready' }) { @{ status = 'running'; detail = "$($items.Count) instance(s) still active or dehydrated" } | ConvertTo-Json -Compress }
  else { @{ status = 'completed' } | ConvertTo-Json -Compress }
  return
}

$items | Group-Object service, status | Sort-Object Count -Descending | ForEach-Object {
  $first = $_.Group | Select-Object -First 1
  [pscustomobject]@{ count = $_.Count; service = $first.service; status = $first.status; oldest = ($_.Group | Sort-Object activated | Select-Object -First 1).activated; error = ("$($first.error)" -replace '\s+', ' ').Substring(0, [Math]::Min(160, "$($first.error)".Length)) }
} | Format-Table -AutoSize -Wrap
