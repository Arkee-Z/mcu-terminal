param(
    [Parameter(Mandatory = $true)][string]$Elf,
    [string]$Probe
)

# Custom PlatformIO upload step for the NUCLEO-F030R8 example.
#
# OpenOCD's ST-Link driver picks the first adapter when more than one ST-Link
# is connected. This kit can have an F103 ST-Link and the Nucleo's onboard
# ST-Link attached at the same time, so this script:
#   1. takes the probe serial from -Probe / MCU_STLINK_SERIAL if given,
#   2. otherwise lists ST-Link serials with pyOCD (via the kit shim) and tries
#      each one with board/st_nucleo_f0.cfg until target examination succeeds,
#   3. flashes the given ELF with that probe via OpenOCD.

$ErrorActionPreference = 'Continue'

function Fail([string]$Message) {
    Write-Host "FLASH ERROR: $Message" -ForegroundColor Red
    exit 1
}

if (-not (Test-Path -LiteralPath $Elf -PathType Leaf)) {
    Fail "ELF not found: $Elf"
}

$elfPath = (Resolve-Path -LiteralPath $Elf).Path
if ($elfPath -match '[{}\r\n]') {
    Fail 'ELF path contains braces or newlines, which OpenOCD cannot handle safely.'
}
$ocdElf = $elfPath -replace '\\', '/'

$core = Join-Path $HOME '.platformio'
if ($env:PLATFORMIO_CORE_DIR) { $core = $env:PLATFORMIO_CORE_DIR }
$ocd = Join-Path $core 'packages\tool-openocd\bin\openocd.exe'
$scripts = Join-Path $core 'packages\tool-openocd\openocd\scripts'
if (-not (Test-Path -LiteralPath $ocd -PathType Leaf)) { Fail "OpenOCD not found at $ocd" }
if (-not (Test-Path -LiteralPath $scripts -PathType Container)) { Fail "OpenOCD scripts not found at $scripts" }

$kitRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..\..')).Path
$shim = Join-Path $kitRoot 'tools\pyocd_shim.py'

function Test-ProbeSerial([string]$Serial) {
    $output = (& $ocd -s $scripts -f board/st_nucleo_f0.cfg -c "adapter serial $Serial" -c "init; shutdown" 2>&1 | Out-String)
    $code = $LASTEXITCODE
    return ($code -eq 0 -and ($output -match 'Examination succeed'))
}

$selected = $null
if ($Probe) {
    if ($Probe -notmatch '^[0-9A-Za-z]+$') { Fail 'Probe serial contains unsupported characters.' }
    if (-not (Test-ProbeSerial $Probe)) { Fail "Probe $Probe could not examine the STM32F030 target." }
    $selected = $Probe
}
elseif ($env:MCU_STLINK_SERIAL) {
    if ($env:MCU_STLINK_SERIAL -notmatch '^[0-9A-Za-z]+$') { Fail 'MCU_STLINK_SERIAL contains unsupported characters.' }
    if (-not (Test-ProbeSerial $env:MCU_STLINK_SERIAL)) { Fail "Probe $($env:MCU_STLINK_SERIAL) could not examine the STM32F030 target." }
    $selected = $env:MCU_STLINK_SERIAL
}
else {
    $candidates = @()
    if (Test-Path -LiteralPath $shim -PathType Leaf) {
        $listText = (& python $shim list 2>&1 | Out-String)
        $matches = [regex]::Matches($listText, 'STM32 STLink\s+([0-9A-Fa-f]{16,})')
        foreach ($m in $matches) {
            if ($candidates -notcontains $m.Groups[1].Value) { $candidates += $m.Groups[1].Value }
        }
    }
    foreach ($candidate in $candidates) {
        Write-Host "Trying ST-Link probe $candidate ..."
        if (Test-ProbeSerial $candidate) { $selected = $candidate; break }
    }
    if (-not $selected) {
        Fail 'No ST-Link probe could examine the STM32F030 target. Run "python tools\pyocd_shim.py list" and pass -Probe <serial> (or set MCU_STLINK_SERIAL).'
    }
}

Write-Host "Flashing $elfPath with ST-Link $selected (OpenOCD board/st_nucleo_f0.cfg) ..."
& $ocd -s $scripts -f board/st_nucleo_f0.cfg -c "adapter serial $selected" -c "program {$ocdElf} verify reset; shutdown"
$flashCode = $LASTEXITCODE
if ($flashCode -ne 0) {
    Write-Host "OpenOCD flash failed with exit code $flashCode." -ForegroundColor Red
}
exit $flashCode
