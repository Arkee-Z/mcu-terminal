#requires -Version 5.1
<#
.SYNOPSIS
  MCU Terminal Kit: build, flash and monitor ESP32 / STM32 from a pure terminal.

.DESCRIPTION
  Run this script from the kit root:

    .\mcu.ps1 doctor
    .\mcu.ps1 detect
    .\mcu.ps1 build  -Target stm32
    .\mcu.ps1 flash  -Target stm32
    .\mcu.ps1 build  -Target esp32 -Project C:\mcu\esp32-blink
    .\mcu.ps1 flash  -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink
    .\mcu.ps1 monitor -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink
    .\mcu.ps1 clean  -Target esp32

  STM32F030R8 (NUCLEO-F030R8; onboard ST-Link + VCP COM8; probe is auto-selected):
    .\mcu.ps1 build   -Target stm32 -Project examples\stm32f030r8-blink
    .\mcu.ps1 flash   -Target stm32 -Project examples\stm32f030r8-blink
    .\mcu.ps1 monitor -Target stm32 -Port COM8 -Project examples\stm32f030r8-blink

  Common options:
    -Target   esp32 | stm32          (required: build, flash, monitor, clean)
    -Port     COM7                   (ESP32 flash/monitor, STM32 monitor)
    -Project  <dir>                  (override examples\<target>-blink)
    -Env      <platformio env>       (override the first [env:...] in platformio.ini)
    -Baud     <n>                    (monitor baud, default 115200)
    -Method   pio | openocd | pyocd | esptool
                                     (flash backend; defaults: pio, esptool for ESP32
                                      -Firmware, openocd for STM32 -Firmware)
    -Firmware <file>                 (prebuilt image for direct flashing)
    -Address  <hex>                  (write address for esptool/STM32 .bin)
    -Mcu      <pyocd target>         (default stm32f103rc; pyOCD is read/small-ELF
                                      convenience only on the 64KB F103 board)
    -AllowSandbox                    (attempt ESP-IDF build inside the DSH sandbox;
                                      normally blocked with an explanation)

  No IDE is used. PlatformIO does the build; esptool, OpenOCD or pyOCD can flash
  directly. For STM32, PlatformIO upload or OpenOCD is the reliable full-image
  path; the pyOCD stm32f103rc target does not match this board's 64KB/1KB-page
  flash and must not be used for full-image restore or chip erase.

  ESP-IDF note: builds must run in a normal PowerShell (DSH workspace-write
  sandbox blocks CMake/Ninja) and from an ASCII-only project path. The kit path
  contains Chinese characters, so copy examples\esp32-blink to C:\mcu\esp32-blink
  and pass -Project C:\mcu\esp32-blink. The script blocks unsafe paths early
  with the exact copy command.

  monitor uses PlatformIO's interactive device monitor; run it in a normal
  PowerShell window (piped/redirected stdin is rejected by PlatformIO).
#>
[CmdletBinding()]
param(
    [Parameter(Position = 0)]
    [string]$Command = 'help',

    [string]$Target,
    [string]$Port,
    [string]$Project,
    [string]$Env,
    [int]$Baud = 115200,
    [string]$Method,
    [string]$Firmware,
    [string]$Address,
    [string]$Mcu,
    [switch]$AllowSandbox
)

$ErrorActionPreference = 'Stop'
$KitRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$script:PythonExe = $null
$script:PythonPrefix = @()
$script:PioSandboxChecked = $false
$script:PioSandboxActive = $false

function Write-Step {
    param([string]$Text)
    Write-Host "==> $Text" -ForegroundColor Cyan
}

function Write-Note {
    param([string]$Text)
    Write-Host "NOTE: $Text" -ForegroundColor Yellow
}

function Fail {
    param([string]$Message)
    Write-Host "ERROR: $Message" -ForegroundColor Red
    exit 1
}

function Invoke-Capture {
    param(
        [string]$Exe,
        [string[]]$Arguments = @()
    )
    $old = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    $code = 1
    $text = ''
    try {
        $text = (& $Exe @Arguments 2>&1 | Out-String)
        $code = $LASTEXITCODE
    }
    catch {
        $text = $_.Exception.Message
        $code = 1
    }
    finally {
        $ErrorActionPreference = $old
    }
    return [pscustomobject]@{ Output = ([string]$text).Trim(); ExitCode = $code }
}

function Resolve-Python {
    if ($script:PythonExe) { return }
    $candidates = @(
        @{ Name = 'python'; Prefix = @() },
        @{ Name = 'py'; Prefix = @('-3') }
    )
    foreach ($candidate in $candidates) {
        $cmd = Get-Command $candidate.Name -ErrorAction SilentlyContinue
        if (-not $cmd) { continue }
        try {
            $probe = Invoke-Capture -Exe $cmd.Source -Arguments (@($candidate.Prefix) + @('-c', 'import sys; print(sys.version_info[0])'))
            if ($probe.ExitCode -eq 0 -and $probe.Output.Trim() -eq '3') {
                $script:PythonExe = $cmd.Source
                $script:PythonPrefix = @($candidate.Prefix)
                return
            }
        }
        catch { }
    }
    Fail 'Python 3 not found. Install Python 3 (python.org) and reopen the terminal.'
}

function Get-PythonArguments {
    param([string[]]$Arguments)
    return @($script:PythonPrefix) + @($Arguments)
}

function Enable-PioSandboxIfNeeded {
    if ($script:PioSandboxChecked) { return }
    $script:PioSandboxChecked = $true
    $homeCore = Join-Path $HOME '.platformio'
    $writable = $false
    try {
        if (-not (Test-Path -LiteralPath $homeCore)) {
            New-Item -ItemType Directory -Force -Path $homeCore | Out-Null
        }
        $probe = Join-Path $homeCore ('.write-probe-{0}' -f $PID)
        [System.IO.File]::WriteAllText($probe, 'ok')
        Remove-Item -LiteralPath $probe -Force -ErrorAction SilentlyContinue
        $writable = $true
    }
    catch {
        $writable = $false
    }
    if (-not $writable) {
        $script:PioSandboxActive = $true
        $sandboxDir = Join-Path $KitRoot 'tools\pio_sandbox'
        if ($env:PYTHONPATH) {
            $env:PYTHONPATH = $sandboxDir + [System.IO.Path]::PathSeparator + $env:PYTHONPATH
        }
        else {
            $env:PYTHONPATH = $sandboxDir
        }
        Write-Note 'PlatformIO core directory (~/.platformio) is not writable here (sandbox). Using kit-local .pio-state state and the bundled compatibility shim; installed platforms/packages are reused.'
    }
}

function Get-PioLauncher {
    Enable-PioSandboxIfNeeded
    $pio = Get-Command pio -ErrorAction SilentlyContinue
    if ($pio) {
        return [pscustomobject]@{ Exe = $pio.Source; Prefix = @(); Label = 'pio' }
    }
    Resolve-Python
    $probe = Invoke-Capture -Exe $script:PythonExe -Arguments (Get-PythonArguments @('-m', 'platformio', '--version'))
    if ($probe.ExitCode -ne 0) {
        Fail 'PlatformIO not found. Install it with: python -m pip install -U platformio'
    }
    $label = ($probe.Output -split "`r?`n" | Where-Object { $_ -match 'PlatformIO' } | Select-Object -First 1)
    if (-not $label) { $label = 'python -m platformio' }
    return [pscustomobject]@{ Exe = $script:PythonExe; Prefix = (Get-PythonArguments @('-m', 'platformio')); Label = $label }
}

function Get-OpenOcdLauncher {
    $pkg = Join-Path $HOME '.platformio\packages\tool-openocd'
    $exe = Join-Path $pkg 'bin\openocd.exe'
    $scripts = Join-Path $pkg 'openocd\scripts'
    if (Test-Path -LiteralPath $exe -PathType Leaf) {
        return [pscustomobject]@{ Exe = $exe; Scripts = $(if (Test-Path -LiteralPath $scripts -PathType Container) { $scripts } else { $null }) }
    }
    $cmd = Get-Command openocd -ErrorAction SilentlyContinue
    if ($cmd) {
        $base = Split-Path -Parent $cmd.Source
        $candidates = @(
            (Join-Path $base '..\share\openocd\scripts'),
            (Join-Path $base '..\openocd\scripts')
        )
        $found = $null
        foreach ($candidate in $candidates) {
            if (Test-Path -LiteralPath $candidate -PathType Container) {
                $found = (Resolve-Path -LiteralPath $candidate).Path
                break
            }
        }
        return [pscustomobject]@{ Exe = $cmd.Source; Scripts = $found }
    }
    return $null
}

function Get-ProjectDir {
    if (-not $Target) { Fail 'Missing -Target esp32|stm32.' }
    if ($Target -notin @('esp32', 'stm32')) { Fail '-Target must be esp32 or stm32.' }
    if ($Project) {
        if (-not (Test-Path -LiteralPath $Project -PathType Container)) {
            Fail "Project directory not found: $Project"
        }
        return (Resolve-Path -LiteralPath $Project).Path
    }
    $dir = Join-Path $KitRoot ("examples\{0}-blink" -f $Target)
    if (-not (Test-Path -LiteralPath (Join-Path $dir 'platformio.ini') -PathType Leaf)) {
        Fail "Example project not found: $dir. Use -Project <dir> to point at another PlatformIO project."
    }
    return $dir
}

function Get-EnvName {
    param([string]$Dir)
    if ($Env) { return $Env }
    $ini = Join-Path $Dir 'platformio.ini'
    if (Test-Path -LiteralPath $ini -PathType Leaf) {
        foreach ($line in Get-Content -LiteralPath $ini -Encoding UTF8) {
            if ($line -match '^\s*\[env:([^\]]+)\]\s*$') {
                return $Matches[1].Trim()
            }
        }
    }
    return $null
}

function Test-EnvUsesEspIdf {
    param([string]$Dir, [string]$EnvName)
    $ini = Join-Path $Dir 'platformio.ini'
    if (-not $EnvName -or -not (Test-Path -LiteralPath $ini -PathType Leaf)) { return $false }
    $inSection = $false
    foreach ($line in Get-Content -LiteralPath $ini -Encoding UTF8) {
        if ($line -match '^\s*\[([^\]]+)\]\s*$') {
            $inSection = ($Matches[1].Trim() -eq ('env:' + $EnvName))
            continue
        }
        if ($inSection -and $line -match '^\s*framework\s*=\s*(.+?)\s*$') {
            return ($Matches[1].Trim().ToLowerInvariant() -eq 'espidf')
        }
    }
    return $false
}

function Assert-EspIdfSandboxAllowed {
    param([string]$Dir)
    if ($Target -ne 'esp32' -or $AllowSandbox) { return }
    $envName = Get-EnvName $Dir
    if (-not (Test-EnvUsesEspIdf $Dir $envName)) { return }
    Enable-PioSandboxIfNeeded
    if ($script:PioSandboxActive) {
        Fail ("ESP-IDF builds use CMake/Ninja. In this workspace-write sandbox, ninja cannot spawn cmd.exe, " +
            "so the build stalls at 'Reading CMake configuration...'. Run this command in a normal PowerShell " +
            "window outside the DSH sandbox instead (the installed ESP-IDF toolchain works there; STM32 and " +
            "Arduino/SCons builds are unaffected). Pass -AllowSandbox to attempt it here anyway.")
    }
}

function Assert-EspIdfPathAllowed {
    param([string]$Dir)
    if ($Target -ne 'esp32') { return }
    $envName = Get-EnvName $Dir
    if (-not (Test-EnvUsesEspIdf $Dir $envName)) { return }
    if ($Dir -notmatch '[^\x00-\x7F]') { return }
    $leaf = Split-Path -Leaf $Dir
    $ascii = Join-Path 'C:\mcu' $leaf
    Fail ("ESP-IDF build path contains non-ASCII characters: $Dir`n" +
        "CMake writes build.ninja for such paths in the system ANSI code page (CP936/GBK here), while PlatformIO's " +
        "ESP-IDF builder reads it as strict UTF-8, so the build fails with UnicodeDecodeError (0xce). Copy the project " +
        "to an ASCII-only path and use -Project:`n" +
        "  Copy-Item -Recurse `"$Dir`" `"$ascii`"`n" +
        "  .\mcu.cmd build -Target esp32 -Project `"$ascii`"`n" +
        "Use the same -Project for flash and monitor. Arduino env (-Env esp32dev-arduino) does not use CMake and is not affected once its framework is installed.")
}

function Get-SerialPortInfo {
    Resolve-Python
    $helper = Join-Path $KitRoot 'tools\list_serial.py'
    $probe = Invoke-Capture -Exe $script:PythonExe -Arguments (Get-PythonArguments @($helper))
    if ($probe.ExitCode -ne 0 -or -not $probe.Output) { return @() }
    try {
        $parsed = $probe.Output | ConvertFrom-Json
    }
    catch {
        return @()
    }
    if ($null -eq $parsed) { return @() }
    if ($parsed -is [System.Management.Automation.PSCustomObject] -and $parsed.PSObject.Properties.Name -contains 'error') {
        return @()
    }
    return @($parsed)
}

function Get-ProbeList {
    Resolve-Python
    $shim = Join-Path $KitRoot 'tools\pyocd_shim.py'
    $probe = Invoke-Capture -Exe $script:PythonExe -Arguments (Get-PythonArguments @($shim, 'list'))
    return $probe
}

function Get-PortHint {
    param($Item)
    $text = ('{0} {1} {2} {3}' -f $Item.device, $Item.description, $Item.hwid, $Item.manufacturer).ToLowerInvariant()
    $vid = '{0:x4}' -f [int]$Item.vid
    $productId = '{0:x4}' -f [int]$Item.pid
    if ($text -match 'cp210|10c4') { return 'CP210x USB-UART bridge: common on ESP32 boards (also used by some STM32 boards). Choose the target explicitly.' }
    if ($text -match 'ch34[01]|1a86') { return 'CH340/CH341 USB-UART bridge: common on ESP32 and STM32 boards. Choose the target explicitly.' }
    if ($text -match 'ft232|ftdi|0403') { return 'FTDI USB-UART bridge. Choose the target explicitly.' }
    if ($text -match '303a|espressif') { return 'Espressif USB device: likely ESP32.' }
    if ($text -match '0483|st-?link|stm32') { return 'ST-Link/ST device.' }
    return ('USB serial device VID:PID={0}:{1}.' -f $vid, $productId)
}

function Show-PortList {
    $ports = @(Get-SerialPortInfo)
    if ($ports.Count -eq 0) {
        Write-Host '  No serial ports reported (pyserial may be missing).'
        return
    }
    $usb = @($ports | Where-Object {
            $_.device -and
            ($_.hwid -notmatch 'BTHENUM') -and
            ($_.description -notmatch 'Bluetooth|蓝牙') -and
            ($_.device -notmatch '^/dev/ttyS\d+$')
        })
    $bluetooth = @($ports | Where-Object { $_.hwid -match 'BTHENUM' -or $_.description -match 'Bluetooth|蓝牙' })
    if ($usb.Count -eq 0) {
        Write-Host '  No USB/UART serial ports found.'
        if ($bluetooth.Count -gt 0) {
            Write-Host ("  Skipped Bluetooth/virtual ports: {0}" -f (($bluetooth | ForEach-Object { $_.device }) -join ', '))
        }
        return
    }
    foreach ($item in $usb) {
        Write-Host ("  {0,-8} {1}" -f $item.device, $item.description)
        Write-Host ("           {0}" -f (Get-PortHint $item))
    }
    if ($bluetooth.Count -gt 0) {
        Write-Host ("  Skipped Bluetooth/virtual ports: {0}" -f (($bluetooth | ForEach-Object { $_.device }) -join ', '))
    }
}

function Show-ProbeList {
    $probe = Get-ProbeList
    if ($probe.ExitCode -ne 0) {
        Write-Host '  pyOCD probe list failed:'
        ($probe.Output -split "`r?`n" | Select-Object -First 4) | ForEach-Object { Write-Host ("    {0}" -f $_) }
        return
    }
    $lines = @($probe.Output -split "`r?`n" | Where-Object { $_.Trim() -ne '' })
    if ($lines.Count -eq 0 -or ($probe.Output -match 'No available debug probes')) {
        Write-Host '  No debug probes found (pyOCD).'
        return
    }
    foreach ($line in $lines) { Write-Host ("  {0}" -f $line) }
}

function Show-Detect {
    Write-Step 'Serial ports (USB/UART)'
    Show-PortList
    Write-Host ''
    Write-Step 'Debug probes (pyOCD)'
    Show-ProbeList
    Write-Host ''
    Write-Note 'ESP32 flash needs a serial port (-Port COMx); STM32 flash uses the ST-Link probe and needs no port.'
}

function Show-Doctor {
    Write-Step 'MCU Terminal Kit doctor'
    Write-Host ("  Kit root   : {0}" -f $KitRoot)
    Write-Host ("  PowerShell : {0} ({1})" -f $PSVersionTable.PSVersion.ToString(), $PSVersionTable.PSEdition)

    $coreMissing = $false

    Resolve-Python
    $py = Invoke-Capture -Exe $script:PythonExe -Arguments (Get-PythonArguments @('--version'))
    Write-Host ("  Python     : {0} [{1}]" -f (($py.Output -split "`r?`n")[0]), $script:PythonExe)

    $pio = Get-Command pio -ErrorAction SilentlyContinue
    if ($pio) {
        $pioProbe = Invoke-Capture -Exe $pio.Source -Arguments @('--version')
    }
    else {
        $pioProbe = Invoke-Capture -Exe $script:PythonExe -Arguments (Get-PythonArguments @('-m', 'platformio', '--version'))
    }
    if ($pioProbe.ExitCode -eq 0) {
        Write-Host ("  PlatformIO : OK  ({0})" -f (($pioProbe.Output -split "`r?`n")[0]))
    }
    else {
        Write-Host '  PlatformIO : MISSING  (python -m pip install -U platformio)'
        $coreMissing = $true
    }

    $esp = Invoke-Capture -Exe $script:PythonExe -Arguments (Get-PythonArguments @('-m', 'esptool', 'version'))
    if ($esp.ExitCode -eq 0) {
        Write-Host ("  esptool    : OK  ({0})" -f (($esp.Output -split "`r?`n")[0]))
    }
    else {
        Write-Host '  esptool    : missing  (python -m pip install -U esptool) - only needed for direct ESP32 flashing'
    }

    $shim = Join-Path $KitRoot 'tools\pyocd_shim.py'
    $pyocd = Invoke-Capture -Exe $script:PythonExe -Arguments (Get-PythonArguments @($shim, '--version'))
    if ($pyocd.ExitCode -eq 0) {
        Write-Host ("  pyOCD      : OK  ({0}) [via tools\pyocd_shim.py]" -f (($pyocd.Output -split "`r?`n")[0]))
    }
    else {
        Write-Host '  pyOCD      : missing  (python -m pip install pyocd) - used for SWD reads and the optional pyOCD flash fallback'
    }

    $ocd = Get-OpenOcdLauncher
    if ($ocd) {
        $ocdWhere = 'bundled with PlatformIO'
        if ($ocd.Exe -notmatch 'tool-openocd') { $ocdWhere = 'from PATH' }
        Write-Host ("  OpenOCD    : OK  ({0})" -f $ocdWhere)
    }
    else {
        Write-Host '  OpenOCD    : missing  (ships with PlatformIO tool-openocd after an STM32 build; needed for -Method openocd / full-image restore)'
    }

    foreach ($exampleDir in @('esp32-blink', 'stm32-blink', 'stm32f030r8-blink')) {
        $ini = Join-Path $KitRoot ("examples\{0}\platformio.ini" -f $exampleDir)
        if (Test-Path -LiteralPath $ini -PathType Leaf) {
            Write-Host ("  Example {0} : present" -f $exampleDir)
        }
        else {
            Write-Host ("  Example {0} : MISSING ({1})" -f $exampleDir, $ini)
        }
    }

    Write-Host ''
    Write-Step 'Serial ports (USB/UART)'
    Show-PortList
    Write-Host ''
    Write-Step 'Debug probes (pyOCD)'
    Show-ProbeList

    if ($coreMissing) {
        Write-Host ''
        Write-Host 'Result: core tool missing (PlatformIO). See docs\troubleshooting.md.' -ForegroundColor Red
        exit 1
    }
    Write-Host ''
    Write-Host 'Result: core tools are ready.' -ForegroundColor Green
}

function Invoke-Build {
    $dir = Get-ProjectDir
    Assert-EspIdfSandboxAllowed $dir
    Assert-EspIdfPathAllowed $dir
    $launcher = Get-PioLauncher
    $pioArgs = @($launcher.Prefix) + @('run', '-d', $dir)
    if ($Env) { $pioArgs += @('-e', $Env) }
    Write-Step ("Building {0}: {1}" -f $Target, $dir)
    & $launcher.Exe @pioArgs
    exit $LASTEXITCODE
}

function Invoke-Clean {
    $dir = Get-ProjectDir
    $launcher = Get-PioLauncher
    $pioArgs = @($launcher.Prefix) + @('run', '-d', $dir, '-t', 'clean')
    if ($Env) { $pioArgs += @('-e', $Env) }
    Write-Step ("Cleaning {0}: {1}" -f $Target, $dir)
    & $launcher.Exe @pioArgs
    exit $LASTEXITCODE
}

function Invoke-Monitor {
    $dir = Get-ProjectDir
    $launcher = Get-PioLauncher
    $pioArgs = @($launcher.Prefix) + @('device', 'monitor', '-d', $dir, '-b', $Baud.ToString())
    if ($Env) { $pioArgs += @('-e', $Env) }
    if ($Port) { $pioArgs += @('-p', $Port) }
    if ($Target -eq 'stm32' -and -not $Port) {
        Write-Note 'STM32 monitor: F103 needs an external USB-UART; NUCLEO-F030R8 uses its onboard ST-Link VCP (COM8 on this machine). Use -Port COMx.'
    }
    Write-Step ("Monitoring {0} (baud {1}); press Ctrl+C to stop" -f $Target, $Baud)
    & $launcher.Exe @pioArgs
    exit $LASTEXITCODE
}

function Invoke-Flash {
    $dir = Get-ProjectDir

    if (-not $Method) {
        if ($Firmware) {
            if ($Target -eq 'esp32') { $Method = 'esptool' } else { $Method = 'openocd' }
        }
        else {
            $Method = 'pio'
        }
    }
    $Method = $Method.ToLowerInvariant()

    if ($Target -eq 'esp32' -and $Method -notin @('pio', 'esptool')) {
        Fail 'ESP32 supports -Method pio or esptool.'
    }
    if ($Target -eq 'stm32' -and $Method -notin @('pio', 'openocd', 'pyocd')) {
        Fail 'STM32 supports -Method pio, openocd or pyocd.'
    }

    if ($Method -eq 'pio') {
        if ($Firmware) {
            Fail '-Firmware is only used with a direct backend: -Method esptool (ESP32), -Method openocd (STM32, default), or -Method pyocd (STM32). Omit -Firmware to flash the built project.'
        }
        Assert-EspIdfSandboxAllowed $dir
        Assert-EspIdfPathAllowed $dir
        $launcher = Get-PioLauncher
        $pioArgs = @($launcher.Prefix) + @('run', '-d', $dir, '-t', 'upload')
        if ($Env) { $pioArgs += @('-e', $Env) }
        if ($Port) { $pioArgs += @('--upload-port', $Port) }
        Write-Step ("Flashing {0} with PlatformIO: {1}" -f $Target, $dir)
        if ($Target -eq 'esp32' -and -not $Port) {
            Write-Note 'No -Port given; PlatformIO will try to auto-detect the ESP32 serial port.'
        }
        & $launcher.Exe @pioArgs
        exit $LASTEXITCODE
    }

    Resolve-Python

    if ($Method -eq 'esptool') {
        if (-not $Port) { Fail 'ESP32 esptool flashing requires -Port COMx.' }
        if (-not $Firmware) { Fail 'ESP32 esptool flashing requires -Firmware <merged.bin>. Build a merged image first (see docs\esp32.md).' }
        if (-not (Test-Path -LiteralPath $Firmware -PathType Leaf)) { Fail "Firmware file not found: $Firmware" }
        if (-not $Address) {
            $Address = '0x0'
            Write-Note 'No -Address given; using 0x0. That is only correct for a merged image (bootloader + partitions + app). A standalone app firmware.bin usually belongs at 0x10000.'
        }
        $fw = (Resolve-Path -LiteralPath $Firmware).Path
        $espArgs = Get-PythonArguments @('-m', 'esptool', '--chip', 'esp32', '--port', $Port, '--baud', '921600', 'write-flash', $Address, $fw)
        Write-Step ("Flashing {0} to ESP32 at {1} on {2} (esptool)" -f $fw, $Address, $Port)
        & $script:PythonExe @espArgs
        exit $LASTEXITCODE
    }

    # Direct STM32 flashing: OpenOCD (reliable for full images) or pyOCD (limited).
    if ($Firmware) {
        if (-not (Test-Path -LiteralPath $Firmware -PathType Leaf)) { Fail "Firmware file not found: $Firmware" }
        $fw = (Resolve-Path -LiteralPath $Firmware).Path
        $ext = [System.IO.Path]::GetExtension($fw).ToLowerInvariant()
        if ($ext -notin @('.bin', '.elf', '.hex')) {
            Fail 'STM32 -Firmware must be a .bin, .elf or .hex file.'
        }
    }
    else {
        $envName = Get-EnvName $dir
        if (-not $envName) { Fail 'Cannot determine a PlatformIO env. Use -Env <name> or -Firmware <file>.' }
        $fw = Join-Path $dir (".pio\build\{0}\firmware.elf" -f $envName)
        if (-not (Test-Path -LiteralPath $fw -PathType Leaf)) {
            Fail "Built firmware not found: $fw. Run build first, or pass -Firmware."
        }
        $ext = '.elf'
    }

    if ($Method -eq 'openocd') {
        if ($fw -match '[{}\r\n]') { Fail 'OpenOCD cannot safely flash a path containing braces or newlines.' }
        $ocd = Get-OpenOcdLauncher
        if (-not $ocd) {
            Fail 'OpenOCD not found. It ships with PlatformIO (tool-openocd) once the STM32 project has been built; install PlatformIO or openocd on PATH.'
        }
        $fwOcd = $fw -replace '\\', '/'
        $ocdArgs = @()
        if ($ocd.Scripts) { $ocdArgs += @('-s', $ocd.Scripts) }
        # Match PlatformIO's proven ST-Link setup for this board: explicit SWD and
        # no SRST/NRST reset (the Blue Pill-style target has no NRST wired).
        $ocdArgs += @('-f', 'interface/stlink.cfg', '-c', 'transport select swd', '-f', 'target/stm32f1x.cfg', '-c', 'reset_config none')
        if ($ext -eq '.bin') {
            if (-not $Address) { $Address = '0x08000000' }
            $program = "program {$fwOcd} $Address verify reset exit"
        }
        else {
            $program = "program {$fwOcd} verify reset exit"
        }
        $ocdArgs += @('-c', $program)
        Write-Step ("Flashing {0} to STM32 with OpenOCD/ST-Link (full-image safe)" -f $fw)
        & $ocd.Exe @ocdArgs
        exit $LASTEXITCODE
    }

    # pyOCD direct flashing: convenient for small ELF builds and read/debug work,
    # but its only built-in F103 target is stm32f103rc (256KB / 2KB pages), while
    # this board is 64KB / 1KB pages. Do not use it for full-image restore.
    Write-Note 'pyOCD stm32f103rc models 256KB/2KB pages; this 64KB board has 1KB pages. Use PlatformIO or -Method openocd for full images/restore; pyOCD is for reads and small ELF convenience.'
    $shim = Join-Path $KitRoot 'tools\pyocd_shim.py'
    $mcuName = $Mcu
    if (-not $mcuName) { $mcuName = 'stm32f103rc' }
    $pyArgs = @($script:PythonPrefix) + @($shim, 'flash', '-W', '-t', $mcuName)
    if ($ext -eq '.bin') {
        if (-not $Address) { $Address = '0x08000000' }
        $pyArgs += @('-a', $Address)
    }
    $pyArgs += $fw
    Write-Step ("Flashing {0} to STM32 ({1}) with pyOCD" -f $fw, $mcuName)
    & $script:PythonExe @pyArgs
    $flashCode = $LASTEXITCODE
    if ($flashCode -eq 0) {
        # pyOCD can leave the core halted when it skips identical pages; resume it.
        $resetArgs = @($script:PythonPrefix) + @($shim, 'reset', '-t', $mcuName)
        & $script:PythonExe @resetArgs
    }
    exit $flashCode
}

function Show-Help {
    Write-Host 'MCU Terminal Kit - pure terminal ESP32 / STM32 workflow'
    Write-Host ''
    Write-Host 'If .\mcu.ps1 is blocked by PowerShell ExecutionPolicy (running scripts is disabled),'
    Write-Host 'use .\mcu.cmd instead. It accepts exactly the same arguments and sets the bypass'
    Write-Host 'for that process only.'
    Write-Host ''
    Write-Host 'Usage (run from the kit root):'
    Write-Host '  .\mcu.ps1 doctor'
    Write-Host '  .\mcu.ps1 detect'
    Write-Host '  .\mcu.ps1 build   -Target esp32|stm32 [-Project <dir>] [-Env <name>]'
    Write-Host '  .\mcu.ps1 flash   -Target esp32|stm32 [-Port COMx] [-Method pio|openocd|esptool|pyocd] [-Firmware <file>] [-Address <hex>] [-Mcu <target>]'
    Write-Host '  .\mcu.ps1 monitor -Target esp32|stm32 [-Port COMx] [-Baud 115200]'
    Write-Host '  .\mcu.ps1 clean   -Target esp32|stm32'
    Write-Host '  optional: -AllowSandbox   attempt an ESP-IDF build even inside the DSH sandbox'
    Write-Host ''
    Write-Host 'Examples:'
    Write-Host '  .\mcu.ps1 build  -Target stm32'
    Write-Host '  .\mcu.ps1 flash  -Target stm32                       # PlatformIO/OpenOCD upload via ST-Link, no COM port'
    Write-Host '  .\mcu.ps1 flash  -Target stm32 -Env f103-serial -Port COM9   # F103 UART bootloader (BOOT0 high)'
    Write-Host '  .\mcu.ps1 monitor -Target stm32 -Port COM9 -Baud 115200      # F103 USART1 (CH340) / F030 VCP is COM8'
    Write-Host '  .\mcu.ps1 flash  -Target stm32 -Firmware backups\original-64k.bin   # OpenOCD restore, full-image safe'
    Write-Host '  .\mcu.ps1 flash  -Target stm32 -Method pyocd         # limited pyOCD fallback (reads / small ELF only)'
    Write-Host '  .\mcu.ps1 build   -Target stm32 -Project examples\stm32f030r8-blink   # NUCLEO-F030R8'
    Write-Host '  .\mcu.ps1 flash   -Target stm32 -Project examples\stm32f030r8-blink   # auto-selects the Nucleo ST-Link'
    Write-Host '  .\mcu.ps1 monitor -Target stm32 -Port COM8 -Project examples\stm32f030r8-blink'
    Write-Host '  .\mcu.ps1 flash  -Target esp32 -Port COM7            # PlatformIO upload'
    Write-Host '  .\mcu.ps1 flash  -Target esp32 -Port COM7 -Method esptool -Firmware merged.bin -Address 0x0'
    Write-Host '  .\mcu.ps1 build   -Target esp32 -Project C:\mcu\esp32-blink -Env esp32dev-arduino  # Arduino (SCons)'
    Write-Host '  .\mcu.ps1 flash   -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink -Env esp32dev-arduino'
    Write-Host '  .\mcu.ps1 monitor -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink -Env esp32dev-arduino'
    Write-Host '  .\mcu.ps1 monitor -Target esp32 -Port COM7'
    Write-Host ''
    Write-Host 'Notes:'
    Write-Host '  - STM32F103 full-image flash/restore: use default PlatformIO upload or -Method openocd (both need ST-Link).'
    Write-Host '  - STM32F103 UART bootloader: BOOT0 high at reset + USB-UART on PA9/PA10. Use'
    Write-Host '    -Env f103-serial -Port COM9 (PlatformIO/stm32flash). The example sets SCB->VTOR so SysTick'
    Write-Host '    works after bootloader GO; set BOOT0 back to 0 for normal power-on boot.'
    Write-Host '  - STM32F103 serial monitor: -Port COM9 (CH340, USART1 115200 8N1 on this machine).'
    Write-Host '  - STM32F030R8: use default -Method pio (examples\stm32f030r8-blink); its upload script'
    Write-Host '    auto-selects the Nucleo ST-Link. -Method openocd/pyocd are NOT adapted for F030.'
    Write-Host '  - pyOCD stm32f103rc does not match the 64KB/1KB-page F103 board; never use it for'
    Write-Host '    full-image restore or chip erase. It is useful for SWD reads and small ELF builds.'
    Write-Host '  - ESP-IDF (CMake/Ninja) builds do not work inside the DSH workspace sandbox; run'
    Write-Host '    ESP32 ESP-IDF build/flash in a normal PowerShell window. STM32 works inside DSH.'
    Write-Host '  - ESP32 Arduino env (SCons) is installed and verified; it can build inside the DSH'
    Write-Host '    terminal. Platform 9.0.0 also declares an unused 933MB riscv32 toolchain; a fresh'
    Write-Host '    install may try to download it (see docs\esp32.md).'
    Write-Host '  - ESP-IDF builds also need an ASCII-only project path. The kit path contains Chinese'
    Write-Host '    characters, so copy the example and use -Project, e.g.:'
    Write-Host '      Copy-Item -Recurse examples\esp32-blink C:\mcu\esp32-blink'
    Write-Host '      .\mcu.cmd build -Target esp32 -Project C:\mcu\esp32-blink'
    Write-Host '      .\mcu.cmd flash -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink'
    Write-Host ''
    Write-Host 'Docs: README.md, docs\route.md, docs\esp32.md, docs\stm32.md, docs\stm32f030.md, docs\troubleshooting.md'
}

$cmd = $Command.ToLowerInvariant()
switch ($cmd) {
    'help' { Show-Help }
    'detect' { Show-Detect }
    'doctor' { Show-Doctor }
    'build' { Invoke-Build }
    'flash' { Invoke-Flash }
    'monitor' { Invoke-Monitor }
    'clean' { Invoke-Clean }
    default {
        Write-Host "Unknown command: $Command" -ForegroundColor Red
        Show-Help
        exit 2
    }
}
