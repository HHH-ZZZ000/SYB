param([string]$Port = "COM3")
$ErrorActionPreference = "Stop"
$serial = [IO.Ports.SerialPort]::new($Port, 115200)
$serial.DtrEnable = $false
$serial.RtsEnable = $false
$serial.ReadTimeout = 800
$sampleLine = $null
try {
    $serial.Open()
    $deadline = [DateTime]::UtcNow.AddSeconds(20)
    while ([DateTime]::UtcNow -lt $deadline) {
        try { $line = ($serial.ReadLine() -replace '\x1B\[[0-9;]*m','').Trim() }
        catch [TimeoutException] { continue }
        if ($line -match '^I \(\d+\) IMU: ACC seq=\d+ X=[+-]?\d+\.\d+ g Y=[+-]?\d+\.\d+ g Z=[+-]?\d+\.\d+ g MAG=\d+\.\d+ g$') {
            $sampleLine = $line
            break
        }
    }
} finally { $serial.Dispose() }
if (!$sampleLine) { throw "No complete IMU sample on $Port." }
$sampleLine | & "$PSScriptRoot/../.venv/Scripts/python.exe" -B "$PSScriptRoot/week10_serial_view.py"
exit $LASTEXITCODE
