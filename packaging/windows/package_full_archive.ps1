<# Package a staged full app payload without model weights. #>
param([string]$SourceDir="$PSScriptRoot\..\..\dist\full-payload",[string]$OutputDir="$PSScriptRoot\..\..\dist\archive",[string]$ArchiveName="Synbai-Music-Studio-0.1.1-full.zip")
$ErrorActionPreference="Stop"; $root=(Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$source=(Resolve-Path (Join-Path $root $SourceDir)).Path; $output=[IO.Path]::GetFullPath((Join-Path $root $OutputDir))
if(Get-ChildItem $source -Recurse -File | Where-Object {$_.Extension -in ".safetensors",".ckpt",".pt",".gguf"}){throw "Model weights are not permitted in the application archive."}
if($ArchiveName -notmatch '^[A-Za-z0-9._-]+\.zip$'){throw "ArchiveName must be a plain .zip filename."}
$required=@("SynbaiMusicStudio.exe","synbai\app.py","runtime\python\python.exe","runtime\acestep-cpp\build\Release\ace-server.exe")
if($required|Where-Object{!(Test-Path (Join-Path $source $_))}){throw "The staged payload is missing full-app runtime components."}
New-Item -ItemType Directory -Force $output|Out-Null; $archive=Join-Path $output $ArchiveName; $checksum="$archive.sha256"
if((Test-Path $archive) -or (Test-Path $checksum)){throw "Refusing to overwrite an existing archive or checksum."}
try{Add-Type -AssemblyName System.IO.Compression.FileSystem;[IO.Compression.ZipFile]::CreateFromDirectory($source,$archive,[IO.Compression.CompressionLevel]::Optimal,$false);$hash=(Get-FileHash $archive -Algorithm SHA256).Hash.ToLowerInvariant();Set-Content $checksum -Encoding ASCII -NoNewline -Value "$hash *$ArchiveName";Write-Output "Archive: $archive ($((Get-Item $archive).Length) bytes)";Write-Output "SHA-256: $hash"}catch{Remove-Item $archive,$checksum -Force -ErrorAction SilentlyContinue;throw}
