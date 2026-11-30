<# Sign one artifact through Azure Artifact Signing using DefaultAzureCredential. #>
param(
    [Parameter(Mandatory = $true)][string]$FilePath,
    [string]$MetadataPath = "$PSScriptRoot\artifact-signing-metadata.json"
)

$ErrorActionPreference = "Stop"
$artifact = (Resolve-Path -LiteralPath $FilePath).Path
$metadata = (Resolve-Path -LiteralPath $MetadataPath).Path
$signTool = $env:SYNBAI_SIGNTOOL_PATH
$dlib = $env:SYNBAI_ARTIFACT_SIGNING_DLIB
if (-not $signTool -or -not (Test-Path -LiteralPath $signTool)) {
    throw "Set SYNBAI_SIGNTOOL_PATH to a supported Windows SDK SignTool.exe."
}
if (-not $dlib -or -not (Test-Path -LiteralPath $dlib)) {
    throw "Set SYNBAI_ARTIFACT_SIGNING_DLIB to Azure.CodeSigning.Dlib.dll."
}

& $signTool sign /v /fd SHA256 /tr "http://timestamp.acs.microsoft.com" `
    /td SHA256 /dlib $dlib /dmdf $metadata $artifact
if ($LASTEXITCODE -ne 0) { throw "Artifact Signing failed." }

$signature = Get-AuthenticodeSignature -LiteralPath $artifact
if ($signature.Status -ne "Valid") {
    throw "The resulting Authenticode signature is not valid."
}
