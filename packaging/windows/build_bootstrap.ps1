<# Build the unsigned developer or CI-signed Inno Setup bootstrapper. #>
param(
    [Parameter(Mandatory = $true)][string]$Version,
    [string]$SourceDir = "$PSScriptRoot\..\..\dist\bootstrap",
    [string]$OutputDir = "$PSScriptRoot\..\..\dist\bootstrap-installer",
    [string]$ArchiveUrl = "",
    [string]$ArchiveSha256 = "33e7dc9a66f3553f062f69dc32fb2714424edee115f892bc6ab2afd3187156b0",
    [string]$ArchivePartsJson = '[{"url":"https://github.com/FXSYNBAI/synbai-music-studio/releases/download/v0.2.2/Synbai-Music-Studio-0.2.1-full.zip.part001","sha256":"55471a4fc9bfc23a96e1ac347b34a053a83b528e9fbb8842c55ba297fee00c2d","size":2100000000},{"url":"https://github.com/FXSYNBAI/synbai-music-studio/releases/download/v0.2.2/Synbai-Music-Studio-0.2.1-full.zip.part002","sha256":"ecec45475dd06fe6ea05628f86dba505df392420f0d5bbe41a7cf67645f88678","size":1952991341}]',
    [switch]$Developer,
    [switch]$Signed
)

$ErrorActionPreference = "Stop"
$repositoryRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..\..")).Path
$compiler = Get-Command ISCC.exe -ErrorAction SilentlyContinue
if (-not $compiler) {
    $localCompiler = Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe"
    if (Test-Path -LiteralPath $localCompiler) { $compiler = Get-Item $localCompiler }
}
if (-not $compiler) { throw "Inno Setup 6 (ISCC.exe) is required." }
$sourcePath = if ([IO.Path]::IsPathRooted($SourceDir)) {
    $SourceDir
} else {
    Join-Path $repositoryRoot $SourceDir
}
$outputPath = if ([IO.Path]::IsPathRooted($OutputDir)) {
    $OutputDir
} else {
    Join-Path $repositoryRoot $OutputDir
}
$source = [IO.Path]::GetFullPath($sourcePath)
$output = [IO.Path]::GetFullPath($outputPath)
$fullPayload = [IO.Path]::GetFullPath((Join-Path $repositoryRoot "dist\full-payload"))
$distRoot = [IO.Path]::GetFullPath((Join-Path $repositoryRoot "dist"))
$distPrefix = $distRoot.TrimEnd([IO.Path]::DirectorySeparatorChar) + [IO.Path]::DirectorySeparatorChar
$fullPayloadPrefix = $fullPayload.TrimEnd([IO.Path]::DirectorySeparatorChar) + [IO.Path]::DirectorySeparatorChar
$sourceUnderDist = $source.StartsWith($distPrefix, [StringComparison]::OrdinalIgnoreCase)
$sourceIsFullPayload = $source.Equals($fullPayload, [StringComparison]::OrdinalIgnoreCase)
$sourceUnderFullPayload = $source.StartsWith($fullPayloadPrefix, [StringComparison]::OrdinalIgnoreCase)
if (-not $sourceUnderDist -or $sourceIsFullPayload -or $sourceUnderFullPayload) {
    throw "SourceDir must be a dedicated bootstrap folder under dist, not the full app payload."
}
$hasArchiveUrl = -not [string]::IsNullOrWhiteSpace($ArchiveUrl)
$hasArchiveHash = -not [string]::IsNullOrWhiteSpace($ArchiveSha256)
$hasArchiveParts = -not [string]::IsNullOrWhiteSpace($ArchivePartsJson)
if (($hasArchiveUrl -and $hasArchiveParts) -or ($hasArchiveHash -ne ($hasArchiveUrl -or $hasArchiveParts))) {
    throw "Configure exactly one archive URL or archive-parts list, with its SHA-256."
}
if ($hasArchiveUrl) {
    $archiveUri = $null
    $validUri = [Uri]::TryCreate($ArchiveUrl, [UriKind]::Absolute, [ref]$archiveUri)
    if (-not $validUri) {
        throw "The archive requires a public HTTPS URL without query strings or credentials and a 64-character SHA-256."
    }
    if ($archiveUri.Scheme -ne [Uri]::UriSchemeHttps -or $archiveUri.UserInfo -or
        $archiveUri.Query -or $archiveUri.Fragment -or
        $ArchiveSha256 -notmatch '^[A-Fa-f0-9]{64}$') {
        throw "The archive requires a public HTTPS URL without query strings or credentials and a 64-character SHA-256."
    }
}
if ($hasArchiveParts) {
    if ($ArchiveSha256 -notmatch '^[A-Fa-f0-9]{64}$') {
        throw "ArchiveSha256 must be a 64-character hash when using archive parts."
    }
    try { $archiveParts = @($ArchivePartsJson | ConvertFrom-Json -ErrorAction Stop) }
    catch { throw "ArchivePartsJson must be a JSON array of URL, SHA-256 and size entries." }
    if ($archiveParts.Count -lt 2 -or $archiveParts.Count -gt 16) {
        throw "ArchivePartsJson must contain between 2 and 16 parts."
    }
    foreach ($part in $archiveParts) {
        $partUri = $null
        if (-not [Uri]::TryCreate([string]$part.url, [UriKind]::Absolute, [ref]$partUri) -or
            $partUri.Scheme -ne [Uri]::UriSchemeHttps -or $partUri.UserInfo -or
            $partUri.Query -or $partUri.Fragment -or
            [string]$part.sha256 -notmatch '^[A-Fa-f0-9]{64}$' -or
            [long]$part.size -le 0 -or [long]$part.size -ge 2147483648) {
            throw "Every archive part needs a public HTTPS URL, SHA-256 and size below 2 GiB."
        }
    }
}
if (-not $Developer -and -not ($hasArchiveUrl -or $hasArchiveParts)) {
    throw "A configured application archive URL and SHA-256 are required for non-developer builds."
}
if ($Signed -and -not ($hasArchiveUrl -or $hasArchiveParts)) {
    throw "A signed bootstrap requires a configured application archive URL and SHA-256."
}

$prepare = Join-Path $PSScriptRoot "prepare_bootstrap.ps1"
& $prepare -OutputDir $source -ArchiveUrl $ArchiveUrl `
    -ArchiveSha256 $ArchiveSha256 -ArchivePartsJson $ArchivePartsJson -CleanOutput
if ($LASTEXITCODE -ne 0) { throw "Bootstrap payload staging failed." }

$approvedEula = Join-Path $source "legal\SYNBAI_EULA.txt"
$developerNotice = Join-Path $source "legal\DEVELOPER_BUILD_NOTICE.txt"
if ($Developer -and -not (Test-Path -LiteralPath $developerNotice)) {
    throw "Developer builds require legal\DEVELOPER_BUILD_NOTICE.txt."
}
if (-not $Developer -and -not (Test-Path -LiteralPath $approvedEula)) {
    throw "Release terms legal\\SYNBAI_EULA.txt are required for a public installer."
}
$forbidden = Get-ChildItem -LiteralPath $source -Recurse -File | Where-Object {
    $_.Extension -in ".safetensors", ".ckpt", ".pt", ".gguf"
}
if ($forbidden) {
    throw "Model/checkpoint files are forbidden in the bootstrap payload."
}

New-Item -ItemType Directory -Force -Path $output | Out-Null
$suffix = if ($Developer) {
    if ($Signed) { "-INTERNAL-SIGNED" } else { "-INTERNAL-UNSIGNED" }
} elseif ($Signed) {
    "-SIGNED"
} else {
    ""
}
$targetPath = Join-Path $output "Synbai-Music-Studio-Setup-$Version$suffix.exe"
if (Test-Path -LiteralPath $targetPath) {
    throw "Refusing to overwrite an existing installer: $targetPath"
}
$arguments = @(
    "/DAppVersion=$Version",
    "/DSourceDir=$source",
    "/DOutputDir=$output"
)
if ($Developer) {
    $arguments += "/DLicenseFile=$developerNotice"
    $arguments += "/DOutputSuffix=$suffix"
} else {
    $arguments += "/DLicenseFile=$approvedEula"
    if ($Signed) { $arguments += "/DOutputSuffix=$suffix" }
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
if (-not (Test-Path -LiteralPath $targetPath)) {
    throw "The installer compiler did not create its expected output."
}
$installerSize = (Get-Item -LiteralPath $targetPath).Length
if ($installerSize -ge 100MB) {
    Remove-Item -LiteralPath $targetPath -Force
    throw "Bootstrap installer exceeded the 100 MB size limit."
}
Write-Output "Bootstrap installer ready: $targetPath ($installerSize bytes)"
