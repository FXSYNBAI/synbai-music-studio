<# Build the launcher and stage the small bootstrap payload. #>
param(
    [string]$OutputDir = "$PSScriptRoot\..\..\dist\bootstrap"
)

$ErrorActionPreference = "Stop"
$project = Join-Path $PSScriptRoot "launcher\SynbaiMusicStudio.Launcher.csproj"
$publish = Join-Path $PSScriptRoot "launcher\bin\publish"
if (-not (Get-Command dotnet -ErrorAction SilentlyContinue)) {
    throw ".NET SDK is required to build the bootstrap launcher."
}

Remove-Item -LiteralPath $publish -Recurse -Force -ErrorAction SilentlyContinue
& dotnet publish $project -c Release -r win-x64 --self-contained true `
    -p:PublishSingleFile=true -p:PublishDir="$publish\"
if ($LASTEXITCODE -ne 0) { throw "Launcher compilation failed." }

New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $OutputDir "legal") | Out-Null
Copy-Item -LiteralPath (Join-Path $publish "SynbaiMusicStudio.exe") -Destination $OutputDir
Copy-Item -LiteralPath (Join-Path $PSScriptRoot "bootstrap.json") -Destination $OutputDir
Copy-Item -LiteralPath (Join-Path $PSScriptRoot "DEVELOPER_BUILD_NOTICE.txt") `
    -Destination (Join-Path $OutputDir "legal\DEVELOPER_BUILD_NOTICE.txt")
