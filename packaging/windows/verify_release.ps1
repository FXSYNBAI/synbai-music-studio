<# Verify signatures and checksums for staged Windows release artifacts. #>
param(
    [Parameter(Mandatory = $true)][string]$ArtifactDirectory,
    [switch]$RequireSignature
)

$ErrorActionPreference = "Stop"
$root = (Resolve-Path -LiteralPath $ArtifactDirectory).Path
$artifacts = Get-ChildItem -LiteralPath $root -File | Where-Object {
    $_.Extension -in ".exe", ".msi", ".msix"
}
if (-not $artifacts) { throw "No Windows release artifacts found." }

foreach ($artifact in $artifacts) {
    $hash = Get-FileHash -LiteralPath $artifact.FullName -Algorithm SHA256
    Write-Output "$($hash.Hash.ToLowerInvariant()) *$($artifact.Name)"
    if ($RequireSignature) {
        $signature = Get-AuthenticodeSignature -LiteralPath $artifact.FullName
        if ($signature.Status -ne "Valid") {
            throw "Invalid Authenticode signature: $($artifact.Name)"
        }
    }
}
