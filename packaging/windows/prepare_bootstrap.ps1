<# Build the launcher and stage the small bootstrap payload. #>
param(
    [string]$OutputDir = "$PSScriptRoot\..\..\dist\bootstrap",
    [string]$ArchiveUrl = "",
    [string]$ArchiveSha256 = "",
    [switch]$IncludeApplicationLauncher,
    [switch]$CleanOutput
)

$ErrorActionPreference = "Stop"
$hasUrl = -not [string]::IsNullOrWhiteSpace($ArchiveUrl)
$hasHash = -not [string]::IsNullOrWhiteSpace($ArchiveSha256)
if ($hasUrl -ne $hasHash) {
    throw "ApplicationArchiveUrl and ApplicationArchiveSha256 must be supplied together."
}
if ($hasUrl) {
    $uri = $null
    $validUri = [Uri]::TryCreate($ArchiveUrl, [UriKind]::Absolute, [ref]$uri)
    if (-not $validUri) {
        throw "The archive requires a public HTTPS URL without query strings or credentials and a 64-character SHA-256."
    }
    if ($uri.Scheme -ne [Uri]::UriSchemeHttps -or $uri.UserInfo -or $uri.Query -or $uri.Fragment -or
        $ArchiveSha256 -notmatch '^[A-Fa-f0-9]{64}$') {
        throw "The archive requires a public HTTPS URL without query strings or credentials and a 64-character SHA-256."
    }
}

$project = Join-Path $PSScriptRoot "launcher\SynbaiMusicStudio.Launcher.csproj"
$publish = Join-Path $PSScriptRoot "launcher\bin\publish"
if (-not (Get-Command dotnet -ErrorAction SilentlyContinue)) {
    throw ".NET SDK is required to build the bootstrap launcher."
}

Remove-Item -LiteralPath $publish -Recurse -Force -ErrorAction SilentlyContinue
& dotnet publish $project -c Release -r win-x64 --self-contained true `
    -p:PublishSingleFile=true -p:PublishDir="$publish\"
if ($LASTEXITCODE -ne 0) { throw "Launcher compilation failed." }

if ($CleanOutput) {
    $repositoryRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..\..")).Path
    $distRoot = [IO.Path]::GetFullPath((Join-Path $repositoryRoot "dist"))
    $distPrefix = $distRoot.TrimEnd([IO.Path]::DirectorySeparatorChar) + [IO.Path]::DirectorySeparatorChar
    $outputPath = [IO.Path]::GetFullPath($OutputDir)
    if (-not $outputPath.StartsWith($distPrefix, [StringComparison]::OrdinalIgnoreCase)) {
        throw "CleanOutput may only clear a staging directory beneath dist."
    }
    Remove-Item -LiteralPath $OutputDir -Recurse -Force -ErrorAction SilentlyContinue
}
New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $OutputDir "legal") | Out-Null
$publishedLauncher = Join-Path $publish "SynbaiMusicStudio.exe"
Copy-Item -LiteralPath $publishedLauncher `
    -Destination (Join-Path $OutputDir "SynbaiMusicStudioBootstrap.exe")
if ($IncludeApplicationLauncher) {
    Copy-Item -LiteralPath $publishedLauncher `
        -Destination (Join-Path $OutputDir "SynbaiMusicStudio.exe")
}
$config = [ordered]@{
    applicationArchiveUrl = $ArchiveUrl
    applicationArchiveSha256 = $ArchiveSha256
}
Set-Content -LiteralPath (Join-Path $OutputDir "bootstrap.json") `
    -Value ($config | ConvertTo-Json -Compress) -Encoding UTF8
Copy-Item -LiteralPath (Join-Path $PSScriptRoot "DEVELOPER_BUILD_NOTICE.txt") `
    -Destination (Join-Path $OutputDir "legal\DEVELOPER_BUILD_NOTICE.txt")
