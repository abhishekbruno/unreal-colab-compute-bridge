param([switch]$Uninstall)
$ErrorActionPreference = 'Stop'
$kit = (Resolve-Path -LiteralPath $PSScriptRoot).Path
$venv = Join-Path $kit '.uccb-venv'
if (-not $Uninstall) {
    Write-Output "Dry run. Remove only the UCCB virtual environment at $venv."
    exit 0
}
if (-not (Test-Path -LiteralPath (Join-Path $venv '.uccb-install') -PathType Leaf)) {
    throw 'UCCB installation marker absent.'
}
$resolved = (Resolve-Path -LiteralPath $venv).Path
$item = Get-Item -LiteralPath $resolved -Force
if ($resolved -ne $venv -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
    throw 'Unsafe UCCB environment path.'
}
Remove-Item -LiteralPath $resolved -Recurse
