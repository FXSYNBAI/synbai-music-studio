<# Build a Microsoft Store MSIX wrapper for the resumable SMS bootstrapper. #>
param(
    [string]$Version = "0.2.3.0",
    [string]$ArchiveUrl = "",
    [string]$ArchiveSha256 = "a61191b42b1627af2b271143fd77fac38275f2cc6cc27b353f5effe39ab2f3c1",
    [string]$ArchivePartsJson = '[{"url":"https://github.com/FXSYNBAI/synbai-music-studio/releases/download/v0.2.3/Synbai-Music-Studio-0.2.3-full.zip.part001","sha256":"8702e51a5ed884550c865ef3abdedb67a0f6f17b99fdb0bba0ebdd1998b73b94","size":2100000000},{"url":"https://github.com/FXSYNBAI/synbai-music-studio/releases/download/v0.2.3/Synbai-Music-Studio-0.2.3-full.zip.part002","sha256":"a91cb4dfbf77dd9fe6deb11c5a4a0702a0b5a49988910f60436f350325269bf3","size":1952974686}]',
    [string]$PackagePublisher = "CN=D5CE8D07-29FA-41D0-8F80-CE121122EAFC",
    [string]$PackageName = "PLOESTEANUDANVICTORPFA.SynbaiMusicStudio",
    [string]$PublisherDisplayName = "PLOESTEANU DAN VICTOR PFA"
)

$ErrorActionPreference = "Stop"
$packagingRoot = $PSScriptRoot
$repositoryRoot = (Resolve-Path -LiteralPath (Join-Path $packagingRoot "..\..")).Path
$distRoot = [IO.Path]::GetFullPath((Join-Path $repositoryRoot "dist"))
$stage = Join-Path $distRoot "msix-staging-0.2.3"
$output = Join-Path $distRoot "msix"
$makeappx = "C:\Program Files (x86)\Windows Kits\10\bin\10.0.26100.0\x64\makeappx.exe"
if (-not (Test-Path -LiteralPath $makeappx)) { throw "Windows SDK makeappx.exe was not found." }

$versionParts = $Version.Split(".")
if ($versionParts.Count -ne 4 -or ($versionParts | Where-Object { $_ -notmatch '^\d+$' -or [int]$_ -gt 65535 })) {
    throw "MSIX Version must have four numeric components, each from 0 to 65535."
}
$hasArchiveUrl = -not [string]::IsNullOrWhiteSpace($ArchiveUrl)
$hasArchiveParts = -not [string]::IsNullOrWhiteSpace($ArchivePartsJson)
if (($hasArchiveUrl -and $hasArchiveParts) -or -not ($hasArchiveUrl -or $hasArchiveParts) -or
    $ArchiveSha256 -notmatch '^[A-Fa-f0-9]{64}$') {
    throw "Provide exactly one HTTPS archive URL or archive-parts list and the full archive SHA-256."
}
if ($hasArchiveUrl) {
    $archiveUri = $null
    if (-not [Uri]::TryCreate($ArchiveUrl, [UriKind]::Absolute, [ref]$archiveUri) -or
        $archiveUri.Scheme -ne "https" -or $archiveUri.UserInfo -or $archiveUri.Query -or $archiveUri.Fragment) {
        throw "ArchiveUrl must be public HTTPS without credentials, query, or fragment."
    }
}
if ($hasArchiveParts) {
    try { $archiveParts = @($ArchivePartsJson | ConvertFrom-Json -ErrorAction Stop) }
    catch { throw "ArchivePartsJson must be a JSON array of URL, SHA-256 and size entries." }
    if ($archiveParts.Count -lt 2 -or $archiveParts.Count -gt 16) {
        throw "ArchivePartsJson must contain between 2 and 16 parts."
    }
    foreach ($part in $archiveParts) {
        $partUri = $null
        if (-not [Uri]::TryCreate([string]$part.url, [UriKind]::Absolute, [ref]$partUri) -or
            $partUri.Scheme -ne "https" -or $partUri.UserInfo -or $partUri.Query -or $partUri.Fragment -or
            [string]$part.sha256 -notmatch '^[A-Fa-f0-9]{64}$' -or
            [long]$part.size -le 0 -or [long]$part.size -ge 2147483648) {
            throw "Every archive part needs a public HTTPS URL, SHA-256 and size below 2 GiB."
        }
    }
}

& (Join-Path $packagingRoot "prepare_bootstrap.ps1") -OutputDir (Join-Path $distRoot "bootstrap") `
    -ArchiveUrl $ArchiveUrl -ArchiveSha256 $ArchiveSha256 -ArchivePartsJson $ArchivePartsJson -CleanOutput
if ($LASTEXITCODE -ne 0) { throw "Bootstrap preparation failed." }

$distPrefix = $distRoot.TrimEnd([IO.Path]::DirectorySeparatorChar) + [IO.Path]::DirectorySeparatorChar
 $fullStage = [IO.Path]::GetFullPath($stage)
if (-not $fullStage.StartsWith($distPrefix, [StringComparison]::OrdinalIgnoreCase)) {
    throw "Refusing to clear a path outside dist."
}
Remove-Item -LiteralPath $fullStage -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $stage, $output | Out-Null
Copy-Item -LiteralPath (Join-Path $distRoot "bootstrap\SynbaiMusicStudioBootstrap.exe") -Destination $stage
Copy-Item -LiteralPath (Join-Path $distRoot "bootstrap\bootstrap.json") -Destination $stage
New-Item -ItemType Directory -Force -Path (Join-Path $stage "legal") | Out-Null
Copy-Item -LiteralPath (Join-Path $distRoot "bootstrap\legal\SYNBAI_EULA.txt") `
    -Destination (Join-Path $stage "legal\SYNBAI_EULA.txt")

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
