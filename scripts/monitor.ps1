param(
    [Parameter(Mandatory = $true)]
    [string]$Port
)

. (Join-Path $PSScriptRoot 'common.ps1')
& $ArduinoCli monitor --port $Port --config baudrate=115200 --config dtr=off --config rts=off
exit $LASTEXITCODE
