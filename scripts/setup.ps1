param(
    [string]$Esp32CoreVersion = '3.3.10',
    [string]$EsptoolVersion = '5.3.1'
)

$ErrorActionPreference = 'Stop'
$arduinoCliVersion = '1.5.0'
$arduinoCliSha256 = 'c64062b6924bc302977e6d23a607f0aa6a1019e1418df7b093fa00e0b7381727'
. (Join-Path $PSScriptRoot 'paths.ps1')

$toolsRoot = $ZDToolsRoot
$arduinoCliRoot = Join-Path $toolsRoot 'arduino-cli'
$arduinoCli = Join-Path $arduinoCliRoot 'arduino-cli.exe'
$archive = Join-Path $toolsRoot "arduino-cli-$arduinoCliVersion.zip"
$venvPython = Join-Path $ZDVenvRoot 'Scripts\python.exe'

New-Item -ItemType Directory -Force -Path $arduinoCliRoot | Out-Null

if (-not (Test-Path -LiteralPath $arduinoCli)) {
    $releaseUrl = "https://github.com/arduino/arduino-cli/releases/download/v$arduinoCliVersion/arduino-cli_${arduinoCliVersion}_Windows_64bit.zip"
    Write-Host "Downloading Arduino CLI $arduinoCliVersion..."
    Invoke-WebRequest -Uri $releaseUrl -OutFile $archive
    $actualHash = (Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actualHash -ne $arduinoCliSha256) {
        Remove-Item -LiteralPath $archive
        throw 'Arduino CLI archive checksum verification failed.'
    }
    Expand-Archive -LiteralPath $archive -DestinationPath $arduinoCliRoot -Force
    Remove-Item -LiteralPath $archive
}

$env:ARDUINO_DIRECTORIES_DATA = $ZDArduinoDataRoot
$env:ARDUINO_DIRECTORIES_DOWNLOADS = $ZDArduinoDownloadsRoot
$env:ARDUINO_DIRECTORIES_USER = $ZDArduinoUserRoot
$env:ARDUINO_BOARD_MANAGER_ADDITIONAL_URLS = 'https://espressif.github.io/arduino-esp32/package_esp32_index.json'

Write-Host "Installing Arduino-ESP32 $Esp32CoreVersion in the project..."
& $arduinoCli core update-index
if ($LASTEXITCODE -ne 0) { throw 'Arduino core index update failed.' }
$coreListText = (& $arduinoCli core list --format json | Out-String)
if ($LASTEXITCODE -ne 0) { throw 'Unable to inspect installed Arduino cores.' }
$coreList = $coreListText | ConvertFrom-Json
$installedCore = $coreList.platforms | Where-Object {
    $_.id -eq 'esp32:esp32' -and $_.installed_version -eq $Esp32CoreVersion
}
if ($installedCore) {
    Write-Host "Arduino-ESP32 $Esp32CoreVersion is already installed."
} else {
    & $arduinoCli core install "esp32:esp32@$Esp32CoreVersion"
    if ($LASTEXITCODE -ne 0) { throw 'Arduino-ESP32 installation failed.' }
}

if (-not (Test-Path -LiteralPath $venvPython)) {
    Write-Host 'Creating the project Python environment...'
    & py -3 -m venv $ZDVenvRoot
    if ($LASTEXITCODE -ne 0) { throw 'Python virtual environment creation failed.' }
}

Write-Host "Installing esptool $EsptoolVersion in the project..."
& $venvPython -m pip install --disable-pip-version-check "esptool==$EsptoolVersion"
if ($LASTEXITCODE -ne 0) { throw 'esptool installation failed.' }

Write-Host 'Toolchain ready.'
& $arduinoCli version
& $venvPython -m esptool version
