<#
.SYNOPSIS
  Write out the compiled XSLT (and extension-object XML) of every BizTalk map in one or more assemblies.

.DESCRIPTION
  Read-only. Loads the map assemblies, finds classes deriving from Microsoft.XLANGs.BaseTypes.TransformBase,
  and writes XmlContent (the XSLT) and XsltArgumentListContent (external assembly calls) per map.
  Needs Microsoft.XLANGs.BaseTypes (present on BizTalk servers and developer machines).
  For assemblies without source, unpack the application MSI first: msiexec /a App.msi /qb TARGETDIR=C:\unpacked

.EXAMPLE
  .\Export-BtMapXslt.ps1 -Path C:\unpacked -OutDir C:\bt2node\maps
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory)] [string[]] $Path,
  [Parameter(Mandatory)] [string] $OutDir
)

$ErrorActionPreference = 'Stop'
try { [void][Reflection.Assembly]::Load('Microsoft.XLANGs.BaseTypes, Version=3.0.1.0, Culture=neutral, PublicKeyToken=31bf3856ad364e35') }
catch { [void][Reflection.Assembly]::LoadWithPartialName('Microsoft.XLANGs.BaseTypes') }
$transformBase = [Type]::GetType('Microsoft.XLANGs.BaseTypes.TransformBase, Microsoft.XLANGs.BaseTypes', $false)
if (-not $transformBase) { throw 'Microsoft.XLANGs.BaseTypes is not available here. Run on a BizTalk server or developer machine.' }

New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$dlls = foreach ($p in $Path) { if (Test-Path $p -PathType Container) { Get-ChildItem $p -Recurse -Filter *.dll } else { Get-Item $p } }
$index = @()
foreach ($dll in $dlls) {
  try { $asm = [Reflection.Assembly]::LoadFrom($dll.FullName) } catch { Write-Warning "skip $($dll.Name): $($_.Exception.Message)"; continue }
  try { $types = $asm.GetTypes() } catch [Reflection.ReflectionTypeLoadException] { $types = $_.Exception.Types | Where-Object { $_ } }
  foreach ($t in $types) {
    if (-not $t.IsClass -or $t.IsAbstract -or -not $transformBase.IsAssignableFrom($t)) { continue }
    try {
      $map = [Activator]::CreateInstance($t)
      $name = $t.FullName
      $xsltFile = Join-Path $OutDir "$name.xslt"
      [IO.File]::WriteAllText($xsltFile, $map.XmlContent, [Text.Encoding]::UTF8)
      $ext = $map.XsltArgumentListContent
      $extFile = $null
      if ($ext -and $ext.Trim()) { $extFile = Join-Path $OutDir "$name.extobj.xml"; [IO.File]::WriteAllText($extFile, $ext, [Text.Encoding]::UTF8) }
      $xslt = $map.XmlContent
      $index += [pscustomobject]@{
        map = $name; assembly = $dll.Name; xslt = $xsltFile; extensionObjects = $extFile
        inlineScripts = ([regex]::Matches($xslt, '<msxsl:script')).Count
        userCSharpCalls = (([regex]::Matches($xslt, 'userCSharp:(\w+)') | ForEach-Object { $_.Groups[1].Value }) | Sort-Object -Unique) -join ','
        externalCalls = (([regex]::Matches($xslt, '(ScriptNS\d+):(\w+)') | ForEach-Object { $_.Value }) | Sort-Object -Unique) -join ','
        sourceSchemas = ($map.SourceSchemas -join ','); targetSchemas = ($map.TargetSchemas -join ',')
      }
      Write-Host "map $name"
    } catch { Write-Warning "could not read map $($t.FullName): $($_.Exception.Message)" }
  }
}
$index | ConvertTo-Json -Depth 3 | Set-Content -Path (Join-Path $OutDir 'maps-index.json') -Encoding UTF8
Write-Host "Wrote $($index.Count) map(s) to $OutDir (maps-index.json lists inline scripts and external calls per map)."
