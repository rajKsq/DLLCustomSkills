<#
.SYNOPSIS
  Export binding files (and optionally MSIs) for every BizTalk application, ready for `bt2node inventory`.

.DESCRIPTION
  Read-only for BizTalk. Runs BTSTask ListApps / ExportBindings (and ExportApp with -IncludeMsi).
  Exported bindings and MSIs do not contain passwords.
  Run on a BizTalk server or a machine with the BizTalk admin tools, as a BizTalk administrator or operator.

.EXAMPLE
  .\Export-BtBindings.ps1 -OutDir C:\bt2node\export
  .\Export-BtBindings.ps1 -OutDir C:\bt2node\export -Application Orders,Invoices -IncludeMsi
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory)] [string] $OutDir,
  [string[]] $Application,
  [switch] $IncludeMsi,
  [string] $Server,
  [string] $Database = 'BizTalkMgmtDb'
)

$ErrorActionPreference = 'Stop'
$btstask = Get-Command BTSTask.exe -ErrorAction SilentlyContinue
if (-not $btstask) {
  if ($env:BTSINSTALLPATH -and (Test-Path (Join-Path $env:BTSINSTALLPATH 'BTSTask.exe'))) { $btstask = Join-Path $env:BTSINSTALLPATH 'BTSTask.exe' }
  else { throw 'BTSTask.exe not found. Run this on a machine with the BizTalk administration tools.' }
} else { $btstask = $btstask.Source }

New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$common = @()
if ($Server) { $common += "/Server:$Server"; $common += "/Database:$Database" }

if (-not $Application) {
  $list = & $btstask ListApps @common 2>&1 | Out-String
  $Application = [regex]::Matches($list, '-ApplicationName="([^"]+)"') | ForEach-Object { $_.Groups[1].Value }
  $Application = $Application | Where-Object { $_ -notin @('BizTalk.System', 'BizTalk EDI Application', 'RosettaNet') }
}

$summary = @()
foreach ($app in $Application) {
  $safe = ($app -replace '[^\w.-]', '_')
  $bind = Join-Path $OutDir "$safe.BindingInfo.xml"
  Write-Host "Exporting bindings for $app"
  & $btstask ExportBindings "/ApplicationName:$app" "/Destination:$bind" @common | Out-Null
  $row = [ordered]@{ application = $app; bindings = $bind }
  if ($IncludeMsi) {
    $msi = Join-Path $OutDir "$safe.msi"
    Write-Host "Exporting MSI for $app"
    & $btstask ExportApp "/ApplicationName:$app" "/Package:$msi" @common | Out-Null
    $row.msi = $msi
  }
  $summary += [pscustomobject]$row
}
$summary | ConvertTo-Json | Set-Content -Path (Join-Path $OutDir 'export-summary.json') -Encoding UTF8
Write-Host "Exported $($summary.Count) application(s) to $OutDir. Next: node tools/bt2node/bin/bt2node.mjs inventory $OutDir <source folders>"
