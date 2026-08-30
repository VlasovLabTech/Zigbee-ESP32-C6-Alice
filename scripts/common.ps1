. (Join-Path $PSScriptRoot 'paths.ps1')

$ArduinoCli = Join-Path $ZDToolsRoot 'arduino-cli\arduino-cli.exe'
$EsptoolPython = Join-Path $ZDVenvRoot 'Scripts\python.exe'

$env:ARDUINO_DIRECTORIES_DATA = $ZDArduinoDataRoot
$env:ARDUINO_DIRECTORIES_DOWNLOADS = $ZDArduinoDownloadsRoot
$env:ARDUINO_DIRECTORIES_USER = $ZDArduinoUserRoot
$env:ARDUINO_BOARD_MANAGER_ADDITIONAL_URLS = 'https://espressif.github.io/arduino-esp32/package_esp32_index.json'

$SmokeFqbn = 'esp32:esp32:esp32c6:CDCOnBoot=default,CPUFreq=160,FlashFreq=80,FlashMode=qio,FlashSize=16M,PartitionScheme=default,DebugLevel=info,EraseFlash=none,ZigbeeMode=default'
$MvpFqbn = 'esp32:esp32:esp32c6:CDCOnBoot=default,CPUFreq=160,FlashFreq=80,FlashMode=qio,FlashSize=16M,PartitionScheme=zigbee,DebugLevel=info,EraseFlash=none,ZigbeeMode=ed'
$UniversalFqbn = 'esp32:esp32:esp32c6:CDCOnBoot=default,CPUFreq=160,FlashFreq=80,FlashMode=qio,FlashSize=16M,PartitionScheme=zigbee,DebugLevel=info,EraseFlash=none,ZigbeeMode=ed'

if (-not (Test-Path -LiteralPath $ArduinoCli)) {
    throw "Arduino CLI is missing at $ArduinoCli"
}
