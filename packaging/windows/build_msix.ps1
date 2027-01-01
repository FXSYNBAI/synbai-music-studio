<# Build a Microsoft Store MSIX wrapper for the resumable SMS bootstrapper. #>
param(
    [string]$Version = "0.2.0.0",
    [string]$ArchiveUrl = "https://pub-2534784e035342b5b96b08249f3dee44.r2.dev/Synbai-Music-Studio-0.2.0-full.zip",
    [string]$ArchiveSha256 = "DF62CAA3AD98C0828ECB8B33CDE24F099053D7ECD56D323D3DF67331D805C720",
    [string]$PackagePublisher = "CN=D5CE8D07-29FA-41D0-8F80-CE121122EAFC",
    [string]$PackageName = "PLOESTEANUDANVICTORPFA.SynbaiMusicStudio",
    [string]$PublisherDisplayName = "PLOESTEANU DAN VICTOR PFA"
)

$ErrorActionPreference = "Stop"
$packagingRoot = $PSScriptRoot
$repositoryRoot = (Resolve-Path -LiteralPath (Join-Path $packagingRoot "..\..")).Path
$distRoot = [IO.Path]::GetFullPath((Join-Path $repositoryRoot "dist"))
$stage = Join-Path $distRoot "msix-staging"
$output = Join-Path $distRoot "msix"
$makeappx = "C:\Program Files (x86)\Windows Kits\10\bin\10.0.26100.0\x64\makeappx.exe"
if (-not (Test-Path -LiteralPath $makeappx)) { throw "Windows SDK makeappx.exe was not found." }

$versionParts = $Version.Split(".")
if ($versionParts.Count -ne 4 -or ($versionParts | Where-Object { $_ -notmatch '^\d+$' -or [int]$_ -gt 65535 })) {
    throw "MSIX Version must have four numeric components, each from 0 to 65535."
}
if ($ArchiveSha256 -notmatch '^[A-Fa-f0-9]{64}$') { throw "ArchiveSha256 must be a 64-character SHA-256." }
$archiveUri = $null
if (-not [Uri]::TryCreate($ArchiveUrl, [UriKind]::Absolute, [ref]$archiveUri) -or
    $archiveUri.Scheme -ne "https" -or $archiveUri.UserInfo -or $archiveUri.Query -or $archiveUri.Fragment) {
    throw "ArchiveUrl must be public HTTPS without credentials, query, or fragment."
}

& (Join-Path $packagingRoot "prepare_bootstrap.ps1") -OutputDir (Join-Path $distRoot "bootstrap") `
    -ArchiveUrl $ArchiveUrl -ArchiveSha256 $ArchiveSha256 -CleanOutput
if ($LASTEXITCODE -ne 0) { throw "Bootstrap preparation failed." }

$distPrefix = $distRoot.TrimEnd([IO.Path]::DirectorySeparatorChar) + [IO.Path]::DirectorySeparatorChar
foreach ($target in @($stage, $output)) {
    $fullTarget = [IO.Path]::GetFullPath($target)
    if (-not $fullTarget.StartsWith($distPrefix, [StringComparison]::OrdinalIgnoreCase)) {
        throw "Refusing to clear a path outside dist."
    }
    Remove-Item -LiteralPath $fullTarget -Recurse -Force -ErrorAction SilentlyContinue
}
New-Item -ItemType Directory -Force -Path $stage, $output | Out-Null
Copy-Item -LiteralPath (Join-Path $distRoot "bootstrap\SynbaiMusicStudioBootstrap.exe") -Destination $stage
Copy-Item -LiteralPath (Join-Path $distRoot "bootstrap\bootstrap.json") -Destination $stage

$logoRoot = Join-Path $repositoryRoot "assets\synbai\logo"
Copy-Item -LiteralPath (Join-Path $logoRoot "synbai-logo-150x150.png") -Destination (Join-Path $stage "Square150x150Logo.png")
Copy-Item -LiteralPath (Join-Path $logoRoot "synbai-logo-150x150.png") -Destination (Join-Path $stage "Square44x44Logo.png")
Copy-Item -LiteralPath (Join-Path $logoRoot "synbai-logo-512x512.png") -Destination (Join-Path $stage "StoreLogo.png")

$manifest = @"
<?xml version="1.0" encoding="utf-8"?>
<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10"
         xmlns:uap="http://schemas.microsoft.com/appx/manifest/uap/windows10"
         xmlns:rescap="http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"
         IgnorableNamespaces="uap rescap">
  <Identity Name="$PackageName" Publisher="$PackagePublisher" Version="$Version" ProcessorArchitecture="x64" />
  <Properties>
    <DisplayName>Synbai Music Studio</DisplayName>
    <PublisherDisplayName>$PublisherDisplayName</PublisherDisplayName>
    <Description>Synbai Music Studio for Windows</Description>
    <Logo>StoreLogo.png</Logo>
  </Properties>
  <Dependencies>
    <TargetDeviceFamily Name="Windows.Desktop" MinVersion="10.0.19041.0" MaxVersionTested="10.0.26100.0" />
  </Dependencies>
  <Resources><Resource Language="en-US" /></Resources>
  <Applications>
    <Application Id="App" Executable="SynbaiMusicStudioBootstrap.exe" EntryPoint="Windows.FullTrustApplication">
      <uap:VisualElements DisplayName="Synbai Music Studio" Description="Local AI music generation for Windows" BackgroundColor="#08101F" Square150x150Logo="Square150x150Logo.png" Square44x44Logo="Square44x44Logo.png" />
    </Application>
  </Applications>
  <Capabilities><rescap:Capability Name="runFullTrust" /></Capabilities>
</Package>
"@
$manifestPath = Join-Path $stage "AppxManifest.xml"
Set-Content -LiteralPath $manifestPath -Value $manifest -Encoding utf8
$packagePath = Join-Path $output "Synbai-Music-Studio-$($Version -replace '\.0$','').msix"
& $makeappx pack /d $stage /p $packagePath /o
if ($LASTEXITCODE -ne 0) { throw "makeappx failed to create the MSIX package." }
Write-Output "MSIX package ready for Partner Center: $packagePath"
Write-Output "Package identity: $PackageName / $PackagePublisher"
