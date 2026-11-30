<# Build the unsigned developer or CI-signed Inno Setup bootstrapper. #>
param(
    [Parameter(Mandatory = $true)][string]$Version,
    [string]$SourceDir = "$PSScriptRoot\..\..\dist\bootstrap",
    [string]$OutputDir = "$PSScriptRoot\..\..\dist\installer",
    [switch]$Developer,
    [switch]$Signed
)

$ErrorActionPreference = "Stop"
$compiler = Get-Command ISCC.exe -ErrorAction SilentlyContinue
if (-not $compiler) {
    $localCompiler = Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe"
    if (Test-Path -LiteralPath $localCompiler) { $compiler = Get-Item $localCompiler }
}
if (-not $compiler) { throw "Inno Setup 6 (ISCC.exe) is required." }
$source = (Resolve-Path -LiteralPath $SourceDir).Path
$approvedEula = Join-Path $source "legal\SYNBAI_EULA.txt"
$developerNotice = Join-Path $source "legal\DEVELOPER_BUILD_NOTICE.txt"
if ($Developer -and -not (Test-Path -LiteralPath $developerNotice)) {
    throw "Developer builds require legal\DEVELOPER_BUILD_NOTICE.txt."
}
if (-not $Developer -and -not (Test-Path -LiteralPath $approvedEula)) {
    throw "Approved legal\\SYNBAI_EULA.txt is required; drafts cannot be packaged."
}
$forbidden = Get-ChildItem -LiteralPath $source -Recurse -File | Where-Object {
    $_.Extension -in ".safetensors", ".ckpt", ".pt", ".gguf"
}
if ($forbidden) {
    throw "Model/checkpoint files are forbidden in the bootstrap payload."
}

New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null
$arguments = @(
    "/DAppVersion=$Version",
    "/DSourceDir=$source",
    "/DOutputDir=$OutputDir"
)
if ($Developer) {
    $arguments += "/DLicenseFile=$developerNotice"
    $arguments += "/DOutputSuffix=-INTERNAL-UNSIGNED"
} else {
    $arguments += "/DLicenseFile=$approvedEula"
}
if ($Signed) {
    if (-not $env:SYNBAI_SIGNTOOL_COMMAND) {
        throw "SYNBAI_SIGNTOOL_COMMAND is required for a signed CI build."
    }
    $arguments += "/DSIGNED_BUILD=1"
    $arguments += "/Ssynbai-sign=$($env:SYNBAI_SIGNTOOL_COMMAND)"
}
$arguments += "$PSScriptRoot\SynbaiMusicStudio.iss"
& $compiler.FullName @arguments
if ($LASTEXITCODE -ne 0) { throw "Inno Setup compilation failed." }
