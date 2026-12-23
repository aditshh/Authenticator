# Builds dist\Authenticator.exe
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
uv run --project $root pyinstaller --noconfirm --distpath "$root\dist" --workpath "$root\build" "$PSScriptRoot\authenticator.spec"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Host "Built $root\dist\Authenticator.exe"
