param(
    [string]$PackageZip = "",
    [string]$OutRoot = ""
)

$ErrorActionPreference = "Stop"

$proj  = Split-Path -Parent $PSScriptRoot
$exe   = Join-Path $proj "out\NOVA GX9 固件刷入助手.exe"
$guide = Join-Path $proj "assets\使用说明.txt"

if (-not (Test-Path $exe))   { throw "找不到编译产物，请先运行 build.ps1：$exe" }
if (-not (Test-Path $guide)) { throw "缺少用户说明：$guide" }

if ($PackageZip -eq "") {
    $parent = Split-Path -Parent $proj
    $candidate = Join-Path $parent "gx9nova所需文件分享.zip"
    if (Test-Path $candidate) { $PackageZip = $candidate }
}
if (-not (Test-Path $PackageZip)) { throw "找不到原始素材 zip，请用 -PackageZip 指定：$PackageZip" }

if ($OutRoot -eq "") { $OutRoot = Join-Path $proj "dist" }
$dist = Join-Path $OutRoot "NOVA GX9 安装助手"

# only delete paths we compute ourselves, and only under the project or the requested out root
if (Test-Path $dist) {
    if ((Split-Path -Leaf $dist) -ne "NOVA GX9 安装助手") { throw "拒绝删除非预期目录：$dist" }
    Remove-Item $dist -Recurse -Force
}

$payload = Join-Path $proj "_payload"
if (Test-Path $payload) { Remove-Item $payload -Recurse -Force }
New-Item -ItemType Directory -Force -Path $payload | Out-Null
Write-Host "解压原始素材..."
Expand-Archive -LiteralPath $PackageZip -DestinationPath $payload -Force

$boot = $null
$official = $null
Get-ChildItem $payload -Recurse -Filter "GX9__V15.bin" | ForEach-Object {
    $h = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToLower()
    if ($h -eq "e74d9bc906cd3903207fbefec05dc2f759d2cf3f8c65ae8a55c831ad836cc918") { $boot = $_.FullName }
    elseif ($h -eq "c08354c91d083d74b274c4884ab4f06d3f72e47ea289ea80c9685f2292f5b801") { $official = $_.FullName }
}
if (-not $boot) { throw "素材里没有修改版引导固件（e74d9b...）。" }

New-Item -ItemType Directory -Force -Path `
    (Join-Path $dist "素材\引导固件-修改版"), `
    (Join-Path $dist "素材\官方固件-v1.5-原厂"), `
    (Join-Path $dist "素材\精选LUT"), `
    (Join-Path $dist "文档") | Out-Null

Copy-Item -LiteralPath $exe -Destination (Join-Path $dist "NOVA GX9 固件刷入助手.exe") -Force
Copy-Item -LiteralPath $guide -Destination (Join-Path $dist "使用说明.txt") -Force
Copy-Item -LiteralPath $boot -Destination (Join-Path $dist "素材\引导固件-修改版\GX9__V15.bin") -Force
if ($official) {
    Copy-Item -LiteralPath $official -Destination (Join-Path $dist "素材\官方固件-v1.5-原厂\GX9__V15.bin") -Force
} else {
    Write-Warning "素材里没有官方原厂 v1.5 固件（c08354...），发布包将缺少它。"
}

Get-ChildItem $payload -Recurse -Filter "*.cube" | ForEach-Object {
    Copy-Item -LiteralPath $_.FullName -Destination (Join-Path $dist "素材\精选LUT") -Force
}

$docMap = @(
    @("使用说明.txt", "原包使用说明.txt"),
    @("RELEASE_NOTES.md", "RELEASE_NOTES.md"),
    @("SHA256SUMS.txt", "SHA256SUMS.txt"),
    @("LICENSE", "LICENSE"),
    @("NOTICE", "NOTICE"),
    @("AI部署提示词.txt", "AI部署提示词.txt")
)
foreach ($m in $docMap) {
    $src = Get-ChildItem $payload -Recurse -File | Where-Object { $_.Name -eq $m[0] } | Select-Object -First 1
    if ($src) { Copy-Item -LiteralPath $src.FullName -Destination (Join-Path $dist ("文档\" + $m[1])) -Force }
}

$lines = @()
$lines += "NOVA GX9 固件刷入助手 1.0.1 · 文件校验"
$lines += ("生成时间：" + (Get-Date -Format "yyyy-MM-dd HH:mm:ss"))
$lines += ""
foreach ($item in @(
    @("NOVA GX9 固件刷入助手.exe", "NOVA GX9 固件刷入助手.exe"),
    @("素材\引导固件-修改版\GX9__V15.bin", "素材\引导固件-修改版\GX9__V15.bin"),
    @("素材\官方固件-v1.5-原厂\GX9__V15.bin", "素材\官方固件-v1.5-原厂\GX9__V15.bin"),
    @("使用说明.txt", "使用说明.txt")
)) {
    $p = Join-Path $dist $item[0]
    if (Test-Path $p) {
        $h = (Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLower()
        $s = (Get-Item -LiteralPath $p).Length
        $lines += "$h  $($item[1])  ($s B)"
    }
}
$lines += ""
$lines += "内置文件校验（程序内自动核对）："
$lines += "355bb137cf51589a68ec117d344a132dc36b2bb1b8147436dadae279d38f2a45  GX9LDR.BIN (109884 B)"
$lines += "fbc83da59640c3ea04a3b99011102b31090c277ae18793c301a2a39fe6277427  NOVAUI.BIN (254326 B)"
$lines += "0b182759bd1b56296fb77695715e70f9758ee7815784e357d936162028ed7f72  gx9_setpolicy.py"
$lines += "06d1a4b1fcec86b01d51e30c0ff772954081ffc82276b3a03982fa58b8f7e73c  bake_s5l_gx9.py"
$utf8bom = New-Object System.Text.UTF8Encoding($true)
[System.IO.File]::WriteAllText((Join-Path $dist "校验.txt"), ($lines -join "`r`n") + "`r`n", $utf8bom)

Write-Host ""
Write-Host "发布目录：$dist"
Get-ChildItem $dist | Format-Table Name, Length -AutoSize
