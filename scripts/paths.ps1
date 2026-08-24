$projectItem = Get-Item -LiteralPath (Join-Path $PSScriptRoot '..')
$ProjectRoot = $projectItem.FullName

# Resolve aliases and projected workspace paths through Git when available.
if (Get-Command git -ErrorAction SilentlyContinue) {
    $gitProjectRoot = (& git -C $PSScriptRoot rev-parse --show-toplevel 2>$null | Select-Object -First 1)
    if ($LASTEXITCODE -eq 0 -and $gitProjectRoot -and (Test-Path -LiteralPath $gitProjectRoot)) {
        $ProjectRoot = (Get-Item -LiteralPath $gitProjectRoot).FullName
    }
} elseif ($projectItem.Target -and (Test-Path -LiteralPath $projectItem.Target[0])) {
    $ProjectRoot = $projectItem.Target[0]
}

$ZDToolsRoot = Join-Path $ProjectRoot '.tools'
$ZDVenvRoot = Join-Path $ProjectRoot '.venv'
$ZDArduinoDataRoot = Join-Path $ProjectRoot '.arduino\data'
$ZDArduinoDownloadsRoot = Join-Path $ProjectRoot '.arduino\downloads'
$ZDArduinoUserRoot = Join-Path $ProjectRoot '.arduino\sketchbook'

# Optional machine-specific path overrides belong here and are never tracked.
$localSettings = Join-Path $ProjectRoot '.local\settings.ps1'
if (Test-Path -LiteralPath $localSettings) {
    . $localSettings
}
