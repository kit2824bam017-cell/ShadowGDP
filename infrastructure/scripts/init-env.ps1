# Initializes local `.env` files from `.env.example` templates if they do not exist yet.
$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)

$Pairs = @(
    @{ Source = (Join-Path $RootDir ".env.example"); Target = (Join-Path $RootDir ".env") },
    @{ Source = (Join-Path $RootDir "backend\.env.example"); Target = (Join-Path $RootDir "backend\.env") }
)

foreach ($Pair in $Pairs) {
    if (-not (Test-Path $Pair.Target)) {
        Copy-Item $Pair.Source $Pair.Target
        Write-Host "Created $($Pair.Target) from template. Update secrets before running."
    } else {
        Write-Host "Already exists: $($Pair.Target)"
    }
}
