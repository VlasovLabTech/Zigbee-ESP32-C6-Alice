param(
    [Parameter(Mandatory = $true)]
    [string]$Port,

    [ValidateSet('smoke', 'mvp', 'universal', 'universal-large')]
    [string]$Target = 'mvp'
)

. (Join-Path $PSScriptRoot 'common.ps1')

if ($Target -eq 'smoke') {
    $fqbn = $SmokeFqbn
    $sketchPath = Join-Path $ProjectRoot 'firmware\led_smoke_test'
} elseif ($Target -eq 'mvp') {
    $fqbn = $MvpFqbn
    $sketchPath = Join-Path $ProjectRoot 'firmware\zigbee_on_off_light'
} elseif ($Target -eq 'universal') {
    $fqbn = $UniversalFqbn
    $sketchPath = Join-Path $ProjectRoot 'firmware\universal_zigbee_device'
} else {
    $fqbn = $UniversalFqbn
    $sketchPath = Join-Path $ProjectRoot 'firmware\universal_zigbee_device'
}

$buildPath = Join-Path $ProjectRoot "build\$Target"
if (-not (Test-Path -LiteralPath $buildPath)) {
    throw "Build output is missing. Run scripts\build.ps1 -Target $Target first."
}

$chipResult = (& $EsptoolPython -m esptool --port $Port chip-id 2>&1 | Out-String)
Write-Host $chipResult
if ($LASTEXITCODE -ne 0 -or $chipResult -notmatch 'ESP32-C6') {
    throw "Refusing to upload: $Port was not positively identified as ESP32-C6."
}

& $ArduinoCli upload --port $Port --fqbn $fqbn --build-path $buildPath $sketchPath
exit $LASTEXITCODE
