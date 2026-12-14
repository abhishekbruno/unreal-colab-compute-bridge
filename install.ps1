param([switch]$Install)
$ErrorActionPreference = 'Stop'
$kit = $PSScriptRoot
$venv = Join-Path $kit '.uccb-venv'
$marker = Join-Path $venv '.uccb-install'
if (-not $Install) {
    Write-Output "Dry run. Create offline venv $venv using installed Python dependencies."
    Write-Output "Check pinned dependencies. Emit an MCP config fragment for operator review."
    exit 0
}
if (Test-Path -LiteralPath $venv) { throw "Installation directory already exists." }
python -m venv --without-pip --system-site-packages $venv
if ($LASTEXITCODE -ne 0) { throw "Could not create venv." }
New-Item -ItemType File -Path $marker -ErrorAction Stop | Out-Null
$python = Join-Path $venv 'Scripts/python.exe'
$check = @"
from importlib.metadata import version
from pathlib import Path
import sys
for line in Path(sys.argv[1]).read_text().splitlines():
    name, expected = line.split("==")
    if version(name) != expected:
        raise SystemExit(f"Dependency mismatch: {name}")
"@
& $python -B -c $check (Join-Path $kit 'requirements-windows.lock')
if ($LASTEXITCODE -ne 0) { throw "Offline dependency verification failed." }
@{ mcpServers = @{ uccb = @{
    command = $python
    args = @('-B', (Join-Path $kit 'uccb_stdio.py'), '--root', (Join-Path $kit '.uccb-data'))
} } } | ConvertTo-Json -Depth 6
