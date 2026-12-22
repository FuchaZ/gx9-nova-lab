param(
  [string]$Out = "",
  [switch]$Debug
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$src = Join-Path $PSScriptRoot "src"
$outDir = if ($Out -ne "") { $Out } else { Join-Path $PSScriptRoot "out" }
New-Item -ItemType Directory -Force -Path $outDir | Out-Null

$csc = "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if (-not (Test-Path $csc)) { throw "csc.exe not found" }

$resDir = Join-Path $PSScriptRoot "res"
$res = @(
  "/resource:$resDir\GX9LDR.BIN,res.GX9LDR.BIN",
  "/resource:$resDir\NOVAUI.BIN,res.NOVAUI.BIN",
  "/resource:$resDir\gx9_setpolicy.py,res.gx9_setpolicy.py",
  "/resource:$resDir\usage.txt,res.usage.txt",
  "/resource:$resDir\usage-lite.txt,res.usage-lite.txt",
  "/resource:$resDir\usage-max.txt,res.usage-max.txt",
  "/resource:$resDir\changelog.txt,res.changelog.txt",
  "/resource:$resDir\demo-rom-backup-menu.jpg,res.demo-rom-backup-menu.jpg",
  "/resource:$resDir\demo-rom-backup-submenu.jpg,res.demo-rom-backup-submenu.jpg",
  "/resource:$PSScriptRoot\app.ico,res.app.ico"
)
foreach ($r in $res) {
  $p = ($r -split ",")[0].Substring(10)
  if (-not (Test-Path $p)) { throw "missing resource: $p" }
}

$files = @()
$files += Get-ChildItem (Join-Path $src "*.cs") | ForEach-Object { $_.FullName }
$files += Get-ChildItem (Join-Path $src "Core\*.cs") | ForEach-Object { $_.FullName }
$files += Get-ChildItem (Join-Path $src "UI\*.cs") | ForEach-Object { $_.FullName }

$exeName = "NOVA GX9 固件刷入助手.exe"
$outPath = Join-Path $outDir $exeName

$argsList = @(
  "/nologo",
  "/utf8output",
  "/target:winexe",
  "/platform:anycpu",
  "/codepage:65001",
  "/optimize+",
  "/warn:4",
  "/out:$outPath",
  "/win32icon:$PSScriptRoot\app.ico",
  "/win32manifest:$PSScriptRoot\app.manifest",
  "/reference:System.dll",
  "/reference:System.Core.dll",
  "/reference:System.Drawing.dll",
  "/reference:System.Windows.Forms.dll"
) + $res + $files

Write-Host "Compiling $($files.Count) source files ..."
& $csc @argsList
if ($LASTEXITCODE -ne 0) { throw "compile failed: $LASTEXITCODE" }

$fi = Get-Item $outPath
Write-Host ("OK  {0}  ({1:N0} bytes)" -f $fi.FullName, $fi.Length)
