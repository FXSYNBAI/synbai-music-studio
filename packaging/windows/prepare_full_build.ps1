<# Stage the complete internal app payload from explicit, prebuilt runtimes. #>
param(
    [string]$SourceRoot = "$PSScriptRoot\..\..",
    [Parameter(Mandatory = $true)][string]$PythonRuntimeDir,
    [string]$PythonSitePackagesDir,
    [Parameter(Mandatory = $true)][string]$CppRuntimeDir,
    [string]$OutputDir = "$PSScriptRoot\..\..\dist\full-payload"
)

$ErrorActionPreference = "Stop"
$source = (Resolve-Path -LiteralPath $SourceRoot).Path
$python = (Resolve-Path -LiteralPath $PythonRuntimeDir).Path
$cpp = (Resolve-Path -LiteralPath $CppRuntimeDir).Path
$sitePackages = if ($PythonSitePackagesDir) {
    (Resolve-Path -LiteralPath $PythonSitePackagesDir).Path
} else {
    $null
}
$output = [IO.Path]::GetFullPath($OutputDir)
$pythonExe = Join-Path $python "python.exe"
$cppExe = Join-Path $cpp "ace-server.exe"
if (-not (Test-Path -LiteralPath $pythonExe)) {
    throw "PythonRuntimeDir must contain python.exe."
}
if (-not (Test-Path -LiteralPath $cppExe)) {
    throw "CppRuntimeDir must contain ace-server.exe and its adjacent runtime DLLs."
}
Remove-Item -LiteralPath $output -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $output | Out-Null
$excludedDirectories = @(
    ".git", ".venv", "venv", "dist", "models", "model_cache", "outputs",
    "gradio_outputs", "checkpoints", "runtime", "__pycache__", ".pytest_cache", "node_modules"
)
$excludeArgs = @($excludedDirectories | ForEach-Object { "/XD"; (Join-Path $source $_) })
$excludeArgs += @("/XD", $output)
$excludeArgs += @(
    "/XD", (Join-Path $source "packaging\windows\launcher\bin"),
    "/XD", (Join-Path $source "packaging\windows\launcher\obj")
)
$excludeArgs += @("/XF", ".env", "*.log", "*.safetensors", "*.ckpt", "*.pt", "*.gguf")
& robocopy $source $output /E /COPY:DAT /DCOPY:DAT /R:1 /W:1 /NFL /NDL /NJH /NJS @excludeArgs
if ($LASTEXITCODE -gt 7) { throw "Application source staging failed (robocopy $LASTEXITCODE)." }

$runtimeRoot = Join-Path $output "runtime"
New-Item -ItemType Directory -Force -Path $runtimeRoot | Out-Null
$pythonDestination = Join-Path $runtimeRoot "python"
New-Item -ItemType Directory -Force -Path $pythonDestination | Out-Null
Copy-Item -Path (Join-Path $python "*") -Destination $pythonDestination -Recurse -Force
if ($sitePackages) {
    $sitePackagesDestination = Join-Path $pythonDestination "Lib\site-packages"
    New-Item -ItemType Directory -Force -Path $sitePackagesDestination | Out-Null
    Copy-Item -Path (Join-Path $sitePackages "*") -Destination $sitePackagesDestination -Recurse -Force
}
$cppDestination = Join-Path $runtimeRoot "acestep-cpp\build\Release"
New-Item -ItemType Directory -Force -Path $cppDestination | Out-Null
Copy-Item -Path (Join-Path $cpp "*") -Destination $cppDestination -Recurse -Force

$forbiddenModels = Get-ChildItem -LiteralPath $output -Recurse -File | Where-Object {
    $_.Extension -in ".safetensors", ".ckpt", ".pt", ".gguf"
}
if ($forbiddenModels) {
    throw "Model weights are not permitted in the internal installer payload."
}

& (Join-Path $PSScriptRoot "prepare_bootstrap.ps1") `
    -OutputDir $output -IncludeApplicationLauncher
if ($LASTEXITCODE -ne 0) { throw "Launcher staging failed." }
Remove-Item -LiteralPath (Join-Path $output "SynbaiMusicStudioBootstrap.exe") `
    -Force -ErrorAction SilentlyContinue
Write-Output "Full internal payload staged at $output"
