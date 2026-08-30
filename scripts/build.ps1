param(
    [ValidateSet('smoke', 'mvp', 'universal', 'universal-pcb')]
    [string]$Target = 'mvp'
)

. (Join-Path $PSScriptRoot 'common.ps1')
$extraCompileArgs = @()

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
    $extraCompileArgs = @(
        '--build-property',
        'compiler.cpp.extra_flags=-DZD_OUTPUT_BACKEND=3'
    )
}

$buildPath = Join-Path $ProjectRoot "build\$Target"
New-Item -ItemType Directory -Force -Path $buildPath | Out-Null

& $ArduinoCli compile --fqbn $fqbn --warnings all --build-path $buildPath @extraCompileArgs $sketchPath
exit $LASTEXITCODE
