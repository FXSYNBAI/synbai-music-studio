<# Package the staged full app for publication as a separate download. #>
param(
    [string]$SourceDir = "$PSScriptRoot\..\..\dist\full-payload",
    [string]$OutputDir = "$PSScriptRoot\..\..\dist\archive",
    [string]$ArchiveName = "Synbai-Music-Studio-0.2.0-full.zip"
)

$ErrorActionPreference = "Stop"
$repositoryRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..\..")).Path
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
$source = (Resolve-Path -LiteralPath $sourcePath).Path
$output = [IO.Path]::GetFullPath($outputPath)
$weights = Get-ChildItem -LiteralPath $source -Recurse -File | Where-Object {
    $_.Extension -in ".safetensors", ".ckpt", ".pt", ".gguf"
}
if ($weights) { throw "Model weights are not permitted in the application archive." }
if ($ArchiveName -notmatch '^[A-Za-z0-9._-]+\.zip$') {
    throw "ArchiveName must be a plain .zip filename."
}

$required = @(
    "SynbaiMusicStudio.exe",
    "synbai\app.py",
    "runtime\python\python.exe",
    "runtime\acestep-cpp\build\Release\ace-server.exe"
)
if ($required | Where-Object { -not (Test-Path -LiteralPath (Join-Path $source $_)) }) {
    throw "The staged payload is missing one or more full-app runtime components."
}

New-Item -ItemType Directory -Force -Path $output | Out-Null
$archive = Join-Path $output $ArchiveName
$checksumFile = "$archive.sha256"
if ((Test-Path -LiteralPath $archive) -or (Test-Path -LiteralPath $checksumFile)) {
    throw "Refusing to overwrite an existing archive or checksum."
}

try {
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [IO.Compression.ZipFile]::CreateFromDirectory(
        $source, $archive, [IO.Compression.CompressionLevel]::Optimal, $false)
    $hash = (Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash.ToLowerInvariant()
    Set-Content -LiteralPath $checksumFile -Encoding ASCII -NoNewline `
        -Value "$hash *$ArchiveName"
    $item = Get-Item -LiteralPath $archive
    Write-Output "Archive: $($item.FullName) ($($item.Length) bytes)"
    Write-Output "SHA-256: $hash"
} catch {
    Remove-Item -LiteralPath $archive,$checksumFile -Force -ErrorAction SilentlyContinue
    throw
}
