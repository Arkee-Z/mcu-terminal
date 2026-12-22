# 故障排查（Windows / PowerShell；跨平台 CLI 见 [cross-platform.md](cross-platform.md)；macOS 见 [macos.md](macos.md)）

先跑这两条，把输出留着再往下查：

```powershell
.\mcu.cmd detect
.\mcu.cmd doctor
```

> 如果是新机器/缺工具，先运行跨平台安装器 `python install_toolchain.py`（Windows 也可 `install-toolchain.cmd`；Linux/macOS 用 `./install-toolchain.sh`），它会检查/安装 Python 包、PlatformIO 平台、框架和工具链。用法与限制见 [cross-platform.md](cross-platform.md)。

下文命令都在 kit 根目录执行，`COMx` 换成 `detect` 里实际看到的 USB-UART 口。平台/接线细节见 [stm32f030.md](stm32f030.md)、[stm32.md](stm32.md)、[esp32.md](esp32.md)；学习顺序见 [route.md](route.md)。Linux/macOS 端口名与 `mcu.py` 用法见 [cross-platform.md](cross-platform.md)。

> **macOS 快速排查**：端口是 `/dev/cu.*`；`detect` 会过滤 `hwid == n/a` 的虚拟/蓝牙端口；ST-Link V2-1 若出现“USB 能看到 0483:374b 但没有 VCP/没有探针”，`mcu.py` 会自动设置 USB configuration（`NOTE: macOS ST-Link USB configuration was unset; re-enabled it.`）。完整说明、可执行位、已测试矩阵和已知限制见 [macos.md](macos.md)。

## 本机基线（Windows，写文档时实测）

- 系统：Windows PowerShell 5.1；`Get-ExecutionPolicy -List` 全部 `Undefined`（默认 Restricted），`.\mcu.ps1` 会被拦，`.\mcu.cmd` 正常。
- 工具：Python 3.15.2（`C:\Python315\python.exe`）、PlatformIO Core 6.2.0、esptool 5.7.0、pyOCD 0.47.0 + prettytable 3.19.0、OpenOCD（PlatformIO 自带的 tool-openocd）。
- 探针（2026-12-21 跨平台 CLI 测试时两个）：① 独立 ST-Link V2（`0483:3748`，唯一 ID `37FF71064E57343676BF1443`，无 VCP）→ STM32F103；② 板载 ST-Link V2-1（`0483:374B`，唯一 ID `066CFF343339415043225136`，VCP COM8）→ NUCLEO-F030R8。`pyocd list` 会把 Nucleo 标为 `NUCLEO-F030R8`。F103 默认 PlatformIO 上传与 OpenOCD 恢复此前已实测；F103 串口验证曾走 CH340 UART bootloader（`-Env f103-serial -Port COM9`，BOOT0 高）；pyOCD 仅限读/小镜像，见 [3](#3-pyocd-报-invalid-value-for-hrules)。F030 的烧录：原 CLI 用 PowerShell upload；新 `mcu.py` 用 Python helper 自动选探针（见 [15](#15-多个-st-link--f030-烧录用错探针)）。
- 串口（2026-12-21 跨平台 CLI 测试时）：**COM7**（ESP32 CP210x，`USB VID:PID=10C4:EA60`）+ **COM8**（F030 ST-Link VCP，`0483:374B`）；F103 CH340 当时未连接（此前 F103 串口验证时为 **COM9**，`1A86:7523`，USART1 PA9/PA10）。COM3–COM6 是蓝牙虚拟串口（`BTHENUM`），`detect` 会跳过。
- STM32F103：**已完成串口 monitor 实机验证**（外部 CH340 → COM9；示例加入 USART1 115200 8N1 + `SCB->VTOR` 修正；`flash -Target stm32 -Env f103-serial -Port COM9` 走 UART bootloader 2.31 s 成功；`monitor -Target stm32 -Port COM9` 输出 `LED ON/LED OFF`）。当前 `BOOT0` 高，正常上电运行需切回 0；细节见 [stm32.md](stm32.md) §8 与 [16](#16-stm32f103-uart-bootloader-烧录与-vtor)。
- ESP32：**ESP-IDF 已在普通 PowerShell + ASCII 构建副本 `C:\mcu\esp32-blink` 完成实机验证**（构建 141 s、PlatformIO 上传、esptool 合并镜像直刷、串口输出、交互式 monitor；ESP32-D0WD-V3，MAC `f4:2d:c9:71:3b:68`）。**Arduino env `esp32dev-arduino` 也已于 2026-12-21 验证**（框架 4.40000.0 + esp32-libs 4.0.0；当前终端内 SCons 构建 34.11 s、PlatformIO 上传 12.46 s、串口/monitor、合并镜像直刷 3.7 s）。DSH 沙箱里 ESP-IDF 的 CMake/Ninja 仍会卡在 `Reading CMake configuration...`；Arduino env 用 SCons，不受此限制。平台还声明了非必需的 933MB `toolchain-riscv32-esp`，本机 Arduino 验证时跳过。详见 [esp32.md](esp32.md)、[evidence/esp32-normal-terminal-verification.md](evidence/esp32-normal-terminal-verification.md)、[evidence/esp32-arduino-verification.md](evidence/esp32-arduino-verification.md)。
- STM32F030R8：**已完成实机验证**（`examples\stm32f030r8-blink`：构建首次 195.43 s 含安装 CubeF0、增量 0.97 s、烧录 `Verified OK`、COM8 串口输出 banner + LED ON/OFF、交互式 monitor；原始 64KB 备份写回后回读 SHA256 一致）。细节见 [stm32f030.md](stm32f030.md) 与 [evidence/](evidence/README.md)。
- 这套环境：2026-12-21 跨平台 CLI 测试时 `detect` 显示 `COM7`（ESP32 CP210x）+ `COM8`（F030 VCP）+ 两个 `STM32 STLink`，F103 CH340 未连接；此前 Arduino 验证收尾时曾只剩 COM7。`doctor` 结尾是 `Result: core tools are ready.`。跨平台 CLI 的 `python mcu.py doctor`/`detect` 也可用，详见 [cross-platform.md](cross-platform.md)。以当前 `detect` 为准。
- 在受限沙箱里（本机 `C:\Users\Administrator\.platformio` 不可写）运行 `build/flash/monitor` 时，`mcu.ps1` 会自动启用 `tools\pio_sandbox`：可写缓存放到 kit 本地 `.pio-state\`，复用 `~/.platformio` 的 core/venv/平台/包，并打印一条 `NOTE: PlatformIO core directory (~/.platformio) is not writable here (sandbox)...`；这是预期回退，不是错误（见 [11](#11-沙箱--pip-临时目录--权限错误)）。ESP-IDF 构建在沙箱里会被 CLI 拦截（见 [11](#11-沙箱--pip-临时目录--权限错误)）。

## 症状索引

| 症状 | 小节 |
|---|---|
| 没有 COM 口、设备管理器有感叹号、CP2102/CH340 没驱动 | [1](#1-找不到-com-口--cp2102--ch340-驱动) |
| 端口被占用、monitor 占着端口、`Access is denied` | [2](#2-端口被占用--monitor-占着端口) |
| pyOCD 报 `Invalid value for hrules` | [3](#3-pyocd-报-invalid-value-for-hrules) |
| 构建或 monitor 报 `UnicodeDecodeError`、中文路径问题 | [4](#4-platformio-报-unicodedecodeerrorwindows--中文路径) |
| ESP32 连不上、`Wrong boot mode`、`Timed out waiting for packet header` | [5](#5-esp32-进不了下载模式--连接失败) |
| ST-Link 找不到、`No debug probes found`、探针被占用 | [6](#6-st-link-未识别--权限--被占用) |
| 板型/MCU/环境选错、LED 不亮或目标不对 | [7](#7-板型--mcu-选错) |
| 烧录/校验失败、烧录成功但程序不跑 | [8](#8-烧录--校验失败) |
| monitor 乱码、波特率不对、没输出 | [9](#9-monitor-乱码--波特率不对) |
| `pio` 不是内部或外部命令、`python -m platformio` 的关系 | [10](#10-python--m-platformio-vs-pio) |
| pip/临时目录/沙箱权限错误 | [11](#11-沙箱--pip-临时目录--权限错误) |
| 中文、空格路径或 OneDrive 导致工具失败 | [12](#12-中文--空格路径与-onedrive) |
| STM32 烧录正常但没有串口/没有打印（F103 用 CH340 COM9；F030 用板载 COM8；ESP32 用 COM7） | [13](#13-stm32-monitor-没有串口--烧录正常但看不到打印) |
| `mcu.ps1` 被执行策略拦截、参数报错 | [14](#14-mcups1-被执行策略拦截--命令参数错误) |
| 多个 ST-Link、F030 烧录用错探针、`Failed to read memory at 0x40015808` | [15](#15-多个-st-link--f030-烧录用错探针) |
| F103 UART bootloader 烧录失败 / 烧完只有启动 banner / 复位不运行 | [16](#16-stm32f103-uart-bootloader-烧录与-vtor) |
| ESP32 Arduino env 缺框架、首次下载卡住、933MB riscv32 工具链 | [9.3](#93-其它常见问题)（另见 [esp32.md](esp32.md) §2） |
| pyOCD commander 写文件路径被反斜杠吃掉 | [附](#附pyocd-commander-的文件路径陷阱) |

---

## 1. 找不到 COM 口 / CP2102 / CH340 驱动

**症状**：`detect` 输出 `No USB/UART serial ports found.`；`python -m platformio device list` 只有蓝牙口；设备管理器里板子带黄色感叹号；`-Port COMx` 报 `could not open port`。

**原因**
- 板子没插、USB 线是纯充电线，或当前没接（本机 ESP32 在 COM7；F103 的 CH340 是 COM9、F030 VCP 是 COM8；换机器/线缆时可能重新枚举成别的 COM，以 `detect` 为准）。
- USB-UART 桥驱动没装：CP2102 用 Silicon Labs CP210x VCP，CH340/CH341 用 WCH 驱动。
- 有些 ESP32 板是原生 USB（ESP32-C3/S3 等），不是 CP2102/CH340，驱动和端口行为不同。
- pyserial 缺失时 `detect` 会提示 `No serial ports reported (pyserial may be missing)`。

**修复**
1. 换一根能传数据的 USB 线，直插电脑 USB 口，先不用 hub。
2. 打开设备管理器看"端口 (COM 和 LPT)"或"其他设备"，记录硬件 ID：
   - CP2102：`USB\VID_10C4&PID_EA60`
   - CH340：`USB\VID_1A86&PID_7523`（CH341 为 `PID_5523`）
3. 按硬件 ID 装驱动（Silicon Labs CP210x VCP / WCH CH341SER），装完拔插一次。
4. 装完再跑 `.\mcu.cmd detect`。蓝牙口（COM3–COM6）不是板子口，`detect` 已跳过；`pio device list` 里它们会显示为 `BTHENUM\...`。
5. 如果提示 pyserial 缺失：`python -m pip install pyserial`。

**诊断**

```powershell
.\mcu.cmd detect
python -m platformio device list
[System.IO.Ports.SerialPort]::GetPortNames()
```

---

## 2. 端口被占用 / monitor 占着端口

**症状**：烧录时报 `could not open port 'COMx': PermissionError(13, 'Access is denied.')`、`Resource busy`、`Failed to open serial port`，或卡在 `Connecting...`。

**原因**：同一个口被别的程序打开：另一个 `monitor`、串口助手、Arduino IDE 串口监视器、PuTTY、上次没退出的 monitor。

**修复**
1. 在 monitor 窗口按 `Ctrl+C`，确认回到 PowerShell 提示符。
2. 关闭其它串口工具；`monitor` 和 `flash` 不能同时占用同一个口，flash 前先退出 monitor。
3. 不确定谁占着：看 Python 进程的启动时间/窗口，再决定是否只结束那一个（不要 `taskkill` 所有 Python）。
4. 仍不行就拔插 USB，等 1–2 秒再试。

**诊断**

```powershell
.\mcu.cmd detect
Get-Process python -ErrorAction SilentlyContinue | Select-Object Id,StartTime,Path
```

---

## 3. pyOCD 报 `Invalid value for hrules`

**症状**：直接运行 `python -m pyocd list` 或 `pyocd flash` 时报：

```text
ValueError: Invalid value for hrules. Must be HRuleStyle.
```

也可能出现 `vrules` 同类错误。

**原因**：pyOCD 0.47.0 与 prettytable 3.19.0 不兼容。pyOCD 仍把旧字符串常量赋给 `hrules`/`vrules`，prettytable 3.19 改成只接受枚举，于是直接抛错。这是 Python 包版本问题，不是 ST-Link 或 STM32 板子的问题；本机直连 `python -m pyocd list` 会触发。

**修复**：不要直接调用 `pyocd`，走 kit 的包装（内部启动 `tools\pyocd_shim.py`）：

```powershell
.\mcu.cmd flash -Target stm32
.\mcu.cmd flash -Target stm32 -Method pyocd
```

手工排查时也用 shim，它只在本进程把 `prettytable.HEADER` / `prettytable.NONE` 映射到新枚举，不修改已安装的包：

```powershell
python tools\pyocd_shim.py list
python tools\pyocd_shim.py commander -t stm32f103rc -M attach -c "status"
```

- 不要为了这个错误去降级/覆盖 `prettytable` 或反复 `pip install pyocd`；shim 已处理。
- pyOCD commander 统一显式传 `-M attach`，不要依赖默认连接模式。若 `status` 显示 Halted（例如之前 `-Method pyocd` 烧录跳过写入后留下），`-M attach` 不会自动恢复运行，用 `-c "go"` 或 `python tools\pyocd_shim.py reset -t stm32f103rc` 恢复；`-Method pyocd` 烧录后先确认 Running 再采样。
- 如果 shim 报 `pyOCD is not installed for this Python`：`python -m pip install pyocd`（在普通终端执行）。

**诊断**

```powershell
python -m pip show pyocd prettytable
python tools\pyocd_shim.py list
```

本机正常时 `list` 输出一条 `STM32 STLink`。

> **重要：pyOCD 只适合读寄存器/取证据和小镜像备用，不要用它做整片恢复。** pyOCD 内置目标 `stm32f103rc` 按 256KB 高密度、2KB 页处理，而本板实际是 64KB 中容量、1KB 页：
> - 扇区擦除可能漏掉每个 2KB 扇区里奇数的那 1KB 页；
> - 整片 64KB 备份还原会失败，例如 `flash program page failure (address 0x08000000; result code 0x1)`；
> - 内容与 flash 一致时会跳过写入并打印 `identical ... programmed 0 bytes`，exit 0 不代表一定写了。
>
> 所以：
> - 编译工程的烧录/整片还原用默认的 `.\mcu.cmd flash -Target stm32`（PlatformIO + OpenOCD + ST-Link，本机实测）；
> - 直接烧预编译镜像/还原备份用 `-Method openocd`（`-Firmware` 对 STM32 的默认方法），支持 `.elf` / `.bin` / `.hex`；`.bin` 默认写入 `0x08000000`，整片安全。本机还原原始备份：
>
> ```powershell
> .\mcu.cmd flash -Target stm32 -Firmware backups\stm32f103rc-64k-original-20261220-225446.bin
> ```
>
> - `-Method pyocd` 只作读寄存器/取证据或小 ELF 的备用，**不要**用于整片还原或 chip/mass erase。整片还原的 OpenOCD/PlatformIO 细节见 [stm32.md](stm32.md)。

---

## 4. PlatformIO 报 `UnicodeDecodeError`（Windows / 中文路径）

**症状**：构建时报 `UnicodeDecodeError: 'utf-8' codec can't decode byte 0xce in position ...: invalid continuation byte`（读取 `build.ninja` 时最常见），或其它 `'gbk'` / `'charmap'` 解码错误。本 kit 位于含中文的路径（`...\OneDrive\文档\...\mcu-terminal`），ESP-IDF（CMake + Ninja）构建最容易触发。

**原因（已定位，ESP-IDF/CMake 场景）**
- CMake 的 Ninja 生成器把 `build.ninja` 里的路径按系统 ANSI 代码页写入（本机 CP936/GBK）。中文路径里的"文档"会变成字节 `CE C4 B5 B5`，不是合法 UTF-8；错误里的 `0xce` 就是"文"的 GBK 首字节。
- PlatformIO 的 espidf builder 按 UTF-8 读取 `build.ninja`（提取链接脚本片段），于是抛 `UnicodeDecodeError`。
- 这是 **build.ninja 文件内容**的编码问题：改 `PYTHONUTF8`、`chcp 65001` 或只删 `.pio` 重新生成都可能再次写出同样的 GBK 字节，不能算可靠修复。
- 本机已确认该根因（生成的 `build.ninja` 含 GBK 字节 `CE C4 B5 B5`）；在普通 PowerShell 中把工程复制到纯 ASCII 路径（`C:\mcu\esp32-blink`）后已成功构建、烧录和串口验证（见 [esp32.md](esp32.md) 与 [evidence/esp32-normal-terminal-verification.md](evidence/esp32-normal-terminal-verification.md)）。在 DSH 沙箱里，ESP-IDF 构建会先卡在 Ninja/CMake；这不是编码问题本身。
- 当前 `mcu.ps1` 对 ESP-IDF + 非 ASCII 工程路径会在启动 PlatformIO 前快速报错并提示复制到 `C:\mcu\<工程名>`；报错 `ERROR: ESP-IDF build path contains non-ASCII characters` 就按提示操作。

**修复**
1. 可靠修复：把工程/kit 移到**纯 ASCII 路径**再构建（不要只在中文/OneDrive 路径下重试 ESP-IDF）：

```powershell
$src = "C:\Users\Administrator\OneDrive\文档\deepseek-harness\default-workspace\mcu-terminal"
Copy-Item -Recurse -Force $src "C:\mcu\mcu-terminal"
cd C:\mcu\mcu-terminal
# run this in a normal PowerShell window (not the DSH sandbox), see section 11
.\mcu.cmd build -Target esp32
```

   或只移工程：把示例复制到 ASCII 目录后用 `-Project C:\mcu\esp32-blink`（默认 env `esp32dev` = ESP-IDF；`-Env esp32dev-arduino` 切 Arduino）。
2. 如果只是串口/日志里的中文乱码，设 `chcp 65001`、`$env:PYTHONIOENCODING = "utf-8"`、`$env:PYTHONUTF8 = "1"`，或换 Windows Terminal；这些**不能**修 build.ninja 的解码错误。
3. 源文件（`.c`/`.h`/`.ino`/`.ini`）统一用 UTF-8 保存；含中文注释时不要用 ANSI/GBK 保存。
4. 只是 monitor 显示中文乱码时：固件发 UTF-8，控制台用 `chcp 65001` 或改用 Windows Terminal；PlatformIO monitor 默认按 UTF-8 解码（`--encoding UTF-8`）。详见 [9](#9-monitor-乱码--波特率不对)。

**诊断**

```powershell
python -c "import sys; print(sys.flags.utf8_mode)"
chcp
$env:PYTHONIOENCODING
# 看 build.ninja 是否能按 UTF-8 解码（失败就说明含非 UTF-8 字节；构建副本和 env 名按实际改）：
python -c "open(r'C:\mcu\esp32-blink\.pio\build\esp32dev\build.ninja','rb').read().decode('utf-8')"
```

---

## 5. ESP32 进不了下载模式 / 连接失败

**症状**

```text
Failed to connect to ESP32: Wrong boot mode detected (0x13)! The chip needs to be in download mode.
Timed out waiting for packet header
A fatal error occurred: Failed to connect to ESP32: No serial data received.
```

或 PlatformIO upload 一直卡在 `Connecting...`。

**原因**：复位时 GPIO0 没被拉低（没进下载模式）；板子的 DTR/RTS 自动下载电路不可用；`-Port` 选错或串口被占用；板子供电不足；板子是原生 USB 的 ESP32-C3/S3 等。

**修复**
1. 手动进下载模式：按住 BOOT（GPIO0），点按一下 EN/RST，松开 BOOT；再执行 flash。若仍连不上，按住 BOOT 的同时插 USB，等 esptool 开始输出 `Connecting...` 后松开 BOOT。
2. 用 `.\mcu.cmd detect` 确认 `-Port` 是 USB-UART 口，不是蓝牙口；并确认没有别的程序占用（见 [2](#2-端口被占用--monitor-占着端口)）。
3. 烧录完成后按一下 EN/RST，让芯片从下载模式回到正常启动；同时确认你的电路没有在启动时把 GPIO0 拉低。
4. 换短 USB 线、直插 USB 口重试；默认走 PlatformIO（`-Method pio`）。仍失败时，先构建，再用 esptool 的 `merge-bin`（旧别名 `merge_bin` 仍可用）生成合并镜像，偏移和完整命令见 [esp32.md](esp32.md)，然后用 esptool 直刷：

```powershell
.\mcu.cmd flash -Target esp32 -Port COMx -Method esptool -Firmware merged.bin -Address 0x0
```

esptool 直刷固定 921600 波特率，线材差时更容易失败（见 [8](#8-烧录--校验失败)）。

**诊断**

```powershell
.\mcu.cmd detect
.\mcu.cmd flash -Target esp32 -Port COMx
```

---

## 6. ST-Link 未识别 / 权限 / 被占用

**症状**：`detect` 里 `No debug probes found (pyOCD).` 或 `pyOCD probe list failed`；`python tools\pyocd_shim.py list` 提示没有探针；`libusb_open() failed with LIBUSB_ERROR_ACCESS`；或 `flash -Target stm32` 打不开探针。

**原因**：ST-Link 驱动不对（pyOCD/OpenOCD 走 libusb，Windows 上需要 WinUSB/libusb 驱动）；探针被 STM32CubeProgrammer、Keil、另一个 OpenOCD/pyOCD 占用；USB 线/口接触不良；SWD 排线没接好；ST-Link 固件过旧。

**修复**
1. 先 `.\mcu.cmd detect`。本机正常时会列出 `STM32 STLink`（唯一 ID `37FF71064E57343676BF1443`）。能看到就说明驱动正常，不要重装驱动。
2. 看不到或报 `LIBUSB_ERROR_ACCESS`：关闭占用探针的程序（STM32CubeProgrammer、Keil、其它调试会话/终端），等 1–2 秒或换 USB 口直连再试（刚结束的 pyOCD/OpenOCD 可能还没释放探针）。
3. 仍看不到：在设备管理器确认 ST-Link 已被识别；pyOCD 通过 libusb 访问探针，Windows 上需要 libusb 兼容的驱动（常见做法是用 Zadig 给 ST-Link 装 WinUSB，或装 ST 官方 ST-Link 驱动 STSW-LINK009），以 `pyocd_shim.py list` 能识别为准；装完拔插一次。
4. 检查 SWD：SWDIO、SWCLK、GND 必须接；NRST 可选；3.3V 只在板子没有独立供电时接。排线尽量短。
5. 注意：不要同时给同一个 ST-Link 装两种驱动，也不要在调试工具里抢占它；用 STM32CubeProgrammer 后要完全退出（含后台进程）。

**诊断**

```powershell
.\mcu.cmd detect
python tools\pyocd_shim.py list
```

---

## 7. 板型 / MCU 选错

**症状**：编译、烧录都成功但 LED 不亮或引脚不对；`-Env` 报找不到环境；`-Mcu` 报 target 不存在；ESP32 板型/行为不对；SWD 报设备 ID 不符。

**原因**：`platformio.ini` 的 board/env 与实物不符；STM32F103 不同型号的 flash 容量/密度不同；ESP32 变体（ESP32 / C3 / S2 / S3）选错；pyOCD 目标名与芯片型号不是一一对应。

**修复**
1. STM32 沿用 kit 默认：env `bluepill_f103c8`（64KB 中容量）。env 名沿用 Blue Pill 板级定义，实物不一定是 Blue Pill；以丝印和下面的芯片读数（IDCODE `0x410` + 64KB）为准。pyOCD 内置的 F103 目标目前只有 `stm32f103rc`，kit 的 `-Mcu` 默认就是 `stm32f103rc`；64KB 板也用这个，**不要**改成不存在的 `stm32f103c8`。注意 pyOCD 这个目标按 256KB/2KB 页建模，整片烧写/还原不可靠（见 [3](#3-pyocd-报-invalid-value-for-hrules)）。
2. 只读核对芯片：

```powershell
python tools\pyocd_shim.py commander -t stm32f103rc -M attach -c "read32 0x1FFFF7E0"
python tools\pyocd_shim.py commander -t stm32f103rc -M attach -c "read32 0xE0042000"
```

   - `0x1FFFF7E0` 低 16 位是 flash 容量（KB）。本机返回 `0xFFFF0040` → 64KB。
   - `0xE0042000` 是 DBGMCU ID。本机返回 `0x00006410`，其中 `0x410` 表示 STM32F10x 中容量。
3. ESP32：`esp32dev` 对应经典 ESP32；ESP32-C3/S2/S3 不能套用，要在工程里换对应 board/env 并参考 [esp32.md](esp32.md)。
4. 不确定板子型号就看芯片/板子丝印，对照平台文档；不要靠猜改 `-Mcu`、`-Env`。
5. 上面的寄存器读取都是只读的，不会动 flash 或 option bytes；统一显式加 `-M attach`。若 `status` 显示 Halted（例如之前 `-Method pyocd` 烧录后留下的状态），用 `-c "go"` 或 `python tools\pyocd_shim.py reset -t stm32f103rc` 恢复运行后再读取。

**诊断**

```powershell
.\mcu.cmd doctor
.\mcu.cmd detect
```

---

## 8. 烧录 / 校验失败

**症状**：PlatformIO upload 报错；pyOCD 报 `Programming failed` / `Verify failed`；ESP32 报 `A fatal error occurred: MD5 of file does not match data in flash!`、`Failed to write ...`；或烧录显示成功，但复位后不运行/反复重启。

**原因**：板型/env/MCU 选错；探针或串口被占用；SWD 接线/供电不稳；ESP32 没进下载模式或供电不足；flash 被写保护/RDP；`-Firmware` 直刷的镜像或地址不对；固件自身崩溃（看门狗、HardFault）导致"能烧不跑"。

**修复**
1. 先分清"烧录失败"还是"程序没跑"：烧录成功但 LED 不闪/无串口输出 → 查引脚、有效电平、时钟、启动方式（[7](#7-板型--mcu-选错) 和平台文档）；需要时用 SWD 读寄存器确认程序在跑（[13](#13-stm32-monitor-没有串口--烧录正常但看不到打印)）。
2. STM32：默认 `-Method pio`（PlatformIO/OpenOCD + ST-Link，本机实测上传返回 `** Verified OK **`，约 2 秒）。先关掉占用探针的程序，检查 SWDIO/SWCLK/GND，缩短排线再试。OpenOCD 打印 `Adding extra erase range` 是页对齐的正常提示，不是失败。若默认路径失败，改用同一份 OpenOCD 的直刷（`doctor` 里应显示 `OpenOCD : OK`）：

```powershell
.\mcu.cmd flash -Target stm32 -Method openocd
# full-image restore of the original 64KB backup:
.\mcu.cmd flash -Target stm32 -Firmware backups\stm32f103rc-64k-original-20261220-225446.bin
```

   `-Method openocd` 直接烧 `.pio\build\<env>\firmware.elf`；`-Firmware` 支持 `.elf` / `.bin` / `.hex`，`.bin` 默认写 `0x08000000`。需要备用时还可试 pyOCD 小镜像（先 build；`-Method pyocd` 会打印限制警告，对本板整片还原不可靠）：

```powershell
.\mcu.cmd build -Target stm32
.\mcu.cmd flash -Target stm32 -Method pyocd
```

   pyOCD 打印 `identical ... programmed 0 bytes` 表示 flash 已是该内容，没有写入；要强制重写就用默认的 `.\mcu.cmd flash -Target stm32` 或 `-Method openocd`。不要用 pyOCD 做 chip/mass erase，也不要用显式的 `-Method pyocd` 还原整片；不加 `-Method` 的 `-Firmware` 走 openocd，是安全的。PowerShell 5 会把 OpenOCD 的进度输出显示成红色的 `NativeCommandError`，别慌，看最后是否 `** Verified OK **` / `[SUCCESS]` 和退出码。

3. ESP32：先按 [5](#5-esp32-进不了下载模式--连接失败) 确认下载模式。默认 `-Method pio`。直刷必须同时给 `-Firmware` 和 `-Port`，默认写入地址 `0x0`；合并镜像用 esptool 的 `merge-bin`（旧别名 `merge_bin` 仍可用）生成，偏移和命令见 [esp32.md](esp32.md)；`-Firmware` 不能和默认 `pio` 混用。
4. 校验失败多半是供电/线材：换短而粗的数据线、直插 USB 口、确认 3.3V 稳定。ESP32 直刷可手工降速重试（esptool 5.x 命令名是 `write-flash`，`write_flash` 仍兼容但会提示 deprecated）：

```powershell
python -m esptool --chip esp32 --port COMx --baud 115200 write-flash 0x0 merged.bin
```

5. 不要用 mass erase / option bytes 来"解决"校验失败；除非明确要清空芯片，否则不要执行 chip erase，RDP 打开时清空会丢固件。覆盖前确认已有备份（本机 STM32 原始 64KB 备份在 `backups\`）。
6. 若固件启动后反复重启：LED 可能闪一下又停、串口反复打印启动信息；这通常是固件里触发了 HardFault/看门狗/时钟配置错误，按平台文档检查启动文件和时钟配置，不是烧录器问题。

**诊断**

```powershell
.\mcu.cmd detect
.\mcu.cmd doctor
python tools\pyocd_shim.py commander -t stm32f103rc -M attach -c "status"
```

`-M attach` + `status` 只做检查，不改 flash；若显示 Halted（例如之前 `-Method pyocd` 烧录跳过写入后留下），用 `python tools\pyocd_shim.py reset -t stm32f103rc` 或 commander 的 `-c "go"` 恢复运行。

---

## 9. monitor 乱码 / 波特率不对

**症状**：串口输出乱码、方块或随机字符；开头几行乱码；完全没输出；中文变问号。

**原因**：固件与 monitor 波特率不一致；`-Port` 选到了蓝牙/别的设备；没共地或 TX/RX 没交叉；STM32 时钟源/时钟树配置不对导致 UART 波特率偏差；ESP32 选错 env 或启动日志不完整；中文不是 UTF-8。ESP32 示例 UART0 为 115200（详见 [esp32.md](esp32.md)）。

**修复**
1. 让两端一致：固件 `Serial.begin(115200)` / UART 初始化为 115200，monitor 用 `-Baud 115200`（默认值）；也可先试 9600。

```powershell
.\mcu.cmd monitor -Target stm32 -Port COMx -Baud 115200
.\mcu.cmd monitor -Target esp32 -Port COMx -Baud 115200
```

2. 用 `.\mcu.cmd detect` 确认口；STM32 必须外接 USB-UART（[13](#13-stm32-monitor-没有串口--烧录正常但看不到打印)），TX/RX 交叉、GND 共地。
3. STM32 示例用 HSI 8MHz（HAL 默认）；如果你改了时钟树（HSE/PLL），重新核对 UART 波特率计算。
4. ESP32 复位瞬间可能看到不完整/乱码的启动行（monitor 打开较晚也会错过开头）；按一下 EN/RST，等 app 启动后的输出为准。
5. 中文：固件发 UTF-8，控制台 `chcp 65001` 或换 Windows Terminal；PlatformIO monitor 默认 UTF-8 解码。
6. 看不到启动日志：先打开 monitor，再按复位（STM32 NRST / ESP32 EN）。
7. 怀疑 USB-UART 转接板：把转接板 TX 和 RX 短接，monitor 里输入字符应回显；不回声就是转接板/驱动/端口问题。
8. monitor 报 `pio device monitor requires an interactive terminal on stdin`：这是 PlatformIO 的限制，发生在 stdin 被管道/重定向的后台或自动化环境。请在普通 PowerShell 窗口交互式运行 monitor；脚本里读串口请直接用 pyserial（`pyserial` 已随 PlatformIO 安装）。本机 ESP32 的 monitor 已在普通交互式终端验证（见 [esp32.md](esp32.md) §5）。

**诊断**

```powershell
.\mcu.cmd detect
.\mcu.cmd monitor -Target stm32 -Port COMx -Baud 9600
```

---

## 10. `python -m platformio` vs `pio`

**症状**：`pio : 无法将“pio”项识别为 cmdlet...` / `'pio' is not recognized...`；或 `pio` 能用但 `python -m platformio` 报 `No module named platformio`（或反过来，两者指向不同 Python）。

**原因**：PlatformIO 的 `Scripts` 目录不在 PATH；机器上有多个 Python；`pio` 和 `python` 不是同一个解释器。

**修复**
1. 统一用 `python -m platformio`。kit 的 `mcu.cmd` 会优先用 PATH 里的 `pio`，没有就退回 `python -m platformio`；不要自己到处写死 `pio`。
2. 验证：

```powershell
python -m platformio --version
python --version
where.exe python
```

本机：`C:\Python315\python.exe` + PlatformIO 6.2.0。
3. 想让 `pio` 可用：把对应 Python 的 `Scripts` 目录（如 `C:\Python315\Scripts`）加入 PATH，重开终端；非必需。
4. `python -m platformio` 报 `No module named platformio`：在同一个 Python 里装 `python -m pip install -U platformio`；不要混用 venv 内外的 Python。

**诊断**

```powershell
Get-Command pio -ErrorAction SilentlyContinue
python -m platformio --version
```

---

## 11. 沙箱 / pip 临时目录 / 权限错误

**症状**：pip 安装或 PlatformIO 下载时报 `PermissionError`、`OSError: [WinError 5] Access is denied`、`The system cannot find the path specified`、`[WinError 2]`；报错路径在 `...\Temp\dsh-xxxx`；或出现 `spawn ... EPERM`、`sandbox: file access denied`、子进程管道错误。

**原因**：受限执行环境/沙箱把 `TEMP`/`TMP` 指向一次性目录（本会话曾为 `C:\Users\Administrator\AppData\Local\Temp\dsh-OEdjx6`），限制部分写入/子进程管道，或会话结束即清理；`~/.platformio`（本机 `C:\Users\Administrator\.platformio`）可能不可写，PlatformIO 创建 `platforms.lock` / 包锁文件时失败；pip 缓存和安装目标也需要可写目录与网络。

**修复**
1. 区分两件事：
   - **构建/烧录**：在 DSH 沙箱里也可以用 `.\mcu.cmd`。`mcu.ps1` 发现 `~/.platformio` 不可写时，会自动启用 `tools\pio_sandbox`：只把可写缓存重定向到 kit 本地的 `.pio-state\`，core/venv/平台/包仍复用 `~/.platformio`，包锁文件置空；终端会打印 `NOTE: PlatformIO core directory (~/.platformio) is not writable here (sandbox)...`，这是预期回退。`.pio-state\` 是可删缓存（已进 `.gitignore`）；按 README 的说法删掉不影响源码或备份。STM32 构建不受影响。
   - **ESP-IDF 的 CMake/Ninja 构建**：在 DSH 沙箱里会卡在 `Reading CMake configuration...`（Ninja 的 try_compile 通过 `cmd.exe` 启动失败；最小 CMake+Ninja 工程同样会卡），这不是 ESP32 工程代码的问题，换普通 Windows Terminal 构建。**普通 PowerShell 中已验证可完成**：2026-12-20 用 ASCII 工程副本 `C:\mcu\esp32-blink` 全新构建 141 s，并完成 PlatformIO 上传、esptool 合并镜像直刷、串口和 monitor 验证（[evidence/esp32-normal-terminal-verification.md](evidence/esp32-normal-terminal-verification.md)）。`mcu.ps1` 现在会在沙箱里**默认拦截** ESP-IDF（`esp32dev`）构建并快速报错，避免卡死；`-AllowSandbox` 只用于强行尝试，仍然会卡，不是修复。**Arduino env 用 SCons，不触发该拦截**：本机 2026-12-21 已装框架并在当前终端内完成构建/上传/串口/monitor 验证；首次安装框架包（或平台包）仍需要联网，网络受限时换普通终端安装。因此“DSH 沙箱里不能构建 ESP32”只针对 ESP-IDF，不适用于已装框架的 Arduino env。**另外**，ESP-IDF 工程路径含中文时，`mcu.ps1` 也会快速拦截并提示复制到 ASCII 路径（见第 4 节）。
   - **装包/改环境**（`pip install` 等）：要到普通 Windows Terminal / PowerShell 里做；本机 `~/.platformio` 在沙箱里不可写，别和权限硬碰。
2. 在沙箱里不要绕过 `mcu.cmd` 直接跑 `python -m platformio run`：那样拿不到上面的回退，容易报锁文件/lock 创建失败。手工排查也优先用 `mcu.cmd`；必须在沙箱里直跑 PlatformIO 时，先让 `mcu.ps1` 触发一次回退并保留它设置的环境。
3. 临时目录/缓存权限问题时，可在当前会话显式指定可写目录（用前确认存在且可写）：

```powershell
$env:TEMP = "$env:LOCALAPPDATA\Temp"
$env:TMP  = "$env:LOCALAPPDATA\Temp"
$env:PIP_CACHE_DIR = "C:\pip-cache"
```

   不要随手把 `PLATFORMIO_CORE_DIR` 指到一个全新空目录，否则已装的平台/包不会被复用，需要重新下载；kit 的回退方案已经处理了这点。
4. 只是 pip 缓存权限问题时：`python -m pip install --no-cache-dir <package>`（在普通终端、对应 Python 下）。
5. 下载平台/包失败（网络）时设代理后重试：`$env:HTTPS_PROXY = "http://<proxy>:<port>"`。`doctor` 的 PlatformIO OK 只说明已安装，不代表能联网下载。
6. 不要用长期管理员权限绕过普通构建权限问题；先修临时目录/回退，或换普通终端。

**诊断**

```powershell
$env:TEMP
$env:TMP
Test-Path "$env:USERPROFILE\.platformio"
Test-Path .pio-state
```

看到 `.pio-state` 存在且有 NOTE，说明回退已生效；若 `build` 仍报锁文件/写入失败，把完整 NOTE 和报错保留，换普通终端重试。

---

## 12. 中文 / 空格路径与 OneDrive

**症状**：工具找不到文件、构建报编码错、写 `.pio` 被拒绝或占用、烧录工具报路径不存在；工程挪到别处就正常。本 kit 位于 `...\OneDrive\文档\deepseek-harness\default-workspace\mcu-terminal`（含中文 `文档`，在 OneDrive 下）。

**原因**：ESP-IDF/CMake 会把中文路径按 GBK 写进 `build.ninja`，PlatformIO 按 UTF-8 读，直接 `UnicodeDecodeError`（确认过的根因，见 [4](#4-platformio-报-unicodedecodeerrorwindows--中文路径)）；其它工具链对非 ASCII 路径或 OneDrive 同步锁敏感；OneDrive 同步会占用/延迟文件；旧 `.pio` 缓存记录了旧路径/旧编码；PowerShell 里中文路径未加引号被拆开。

**修复**
1. 最稳：复制到纯英文、非 OneDrive 路径再跑（同 [4](#4-platformio-报-unicodedecodeerrorwindows--中文路径)）：

```powershell
$src = "C:\Users\Administrator\OneDrive\文档\deepseek-harness\default-workspace\mcu-terminal"
Copy-Item -Recurse -Force $src "C:\mcu\mcu-terminal"
cd C:\mcu\mcu-terminal
.\mcu.cmd clean -Target stm32
.\mcu.cmd build -Target stm32
```

（`$src` 按实际位置改。）也可以只把工程移出去，用 `-Project C:\mcu\my-stm32` 指向它。

2. 命令中的路径一律加引号：`"C:\...\mcu-terminal"`。
3. 换路径后先 `clean` 再 build；源文件统一 UTF-8 保存。
4. 文件被 OneDrive 占用/同步冲突时：暂停同步再构建，或把工程移出 OneDrive。

**诊断**

```powershell
$PWD.Path
[Console]::OutputEncoding.WebName
```

---

## 13. STM32 monitor 没有串口 / 烧录正常但看不到打印

**症状**：STM32 能烧录、程序在跑，但 `monitor -Target stm32 -Port COMx` 没有可用的 COM；或串口没有打印。

**原因（分板）**
- **STM32F103**：独立 ST-Link V2 没有虚拟串口（VCP），只有 SWD；串口必须走外部 USB-UART。本机已接 **CH340 → COM9**，示例现在已初始化 USART1（PA9/PA10，115200 8N1）并打印 banner + `LED ON/LED OFF`。如果没输出：确认用了 `-Port COM9`、app 确实在运行（当前 BOOT0 高，复位会回 bootloader；用 UART bootloader 烧录后由 `stm32flash -g` 启动），或检查是否漏了 `SCB->VTOR` 修正（见 [16](#16-stm32f103-uart-bootloader-烧录与-vtor)）。
- **NUCLEO-F030R8**：板载 ST-Link VCP 已经连到 USART2；示例 **已经** 打印，使用 `monitor -Target stm32 -Port COM8 -Project examples\stm32f030r8-blink`（本机已实测）。如果提示没有 COM 或没输出，检查 COM8 是否存在、是否被占用、是否用错 `-Project`。

**修复（F103 外接串口）**
1. 接 3.3V USB-UART：转接板 RX ← STM32 PA9（USART1 TX），转接板 TX → STM32 PA10（USART1 RX），GND ↔ GND。转接板选 3.3V TTL 电平，不要用 RS-232 的 DB9 口。
2. 板子已由 USB/ST-Link 供电时，不要再把转接板的 3.3V 并到板子 3.3V；只保留一边供电，避免电源互灌。
3. 示例已初始化并发送 USART1（115200 8N1）；monitor 波特率用 115200。`COM9` 是本机 CH340，你的机器以 `detect` 为准。
4. 本机已验证：`.\mcu.cmd monitor -Target stm32 -Port COM9 -Baud 115200` 输出连续 `LED ON/LED OFF`；启动 banner 只在 app 开始运行时打印一次，打开 monitor 较晚会只看到 LED 行。当前 UART bootloader/BOOT0 高的情况下，按复位会回 bootloader，不会重跑 app；要完整 banner 需 BOOT0=0 + ST-Link 正常复位。
5. 只想确认程序是否在跑而不接串口：用 SWD 读 `GPIOC->ODR`（`0x4001100C`）的 bit13 是否每 500ms 翻转。加 `-c "go"` 确保内核在跑，读两次对比：

```powershell
python tools\pyocd_shim.py commander -t stm32f103rc -M attach -c "go" -c "sleep 600" -c "read32 0x4001100C" -c "sleep 600" -c "read32 0x4001100C" -c "sleep 600" -c "read32 0x4001100C" -c "sleep 600" -c "read32 0x4001100C"
```

统一显式传 `-M attach`，先 `-c "go"`；`sleep` 单位是毫秒。只读两次可能碰巧相同（500ms 翻转下同值窗口存在），至少读 4 次（推荐 6–7 次），看到 `0x2000` / `0x0000` 交替即可。LED 低电平点亮：bit13 为 0 表示亮，`0x2000` 表示灭。若 `status` 显示 Halted（例如之前 `-Method pyocd` 烧录跳过写入后留下），先 `-c "go"` 或 `python tools\pyocd_shim.py reset -t stm32f103rc` 恢复运行；`-Method pyocd` 烧录后也先确认 Running 再采样。若仍读到固定值，确认板上跑的是 blink 固件（重新 flash 或按复位）。本机已将 F103 的 CH340 串口（COM9）和 monitor 实测通过；F030 的板载 VCP（COM8）、ESP32 的串口（此前 COM7）也已实测。
- F030 直接看串口（不需要外接 USB-UART）：

```powershell
.\mcu.cmd monitor -Target stm32 -Port COM8 -Project examples\stm32f030r8-blink -Baud 115200
```

**诊断**

```powershell
.\mcu.cmd detect
.\mcu.cmd monitor -Target stm32 -Port COM8 -Project examples\stm32f030r8-blink -Baud 115200
.\mcu.cmd monitor -Target stm32 -Port COM9 -Baud 115200   # F103 CH340（本机）
```

---

## 14. `mcu.ps1` 被执行策略拦截 / 命令参数错误

**症状**
- `.\mcu.ps1 : 无法加载文件 ...\mcu.ps1，因为在此系统上禁止运行脚本。` / `running scripts is disabled on this system`
- `.\mcu.cmd` 不是内部或外部命令 / 找不到路径
- `ERROR: Missing -Target esp32|stm32.`
- `ERROR: -Target must be esp32 or stm32.`
- `ERROR: Project directory not found: ...`
- `ERROR: ESP32 esptool flashing requires -Port COMx.` / `requires -Firmware <merged.bin>`
- `ERROR: STM32 supports -Method pio, openocd or pyocd.` / `ERROR: STM32 -Firmware must be a .bin, .elf or .hex file.`
- `ERROR: ESP-IDF build path contains non-ASCII characters: ...`（kit 在中文路径；按报错复制到 `C:\mcu\esp32-blink` 并加 `-Project`）
- `ERROR: ESP-IDF builds use CMake/Ninja...`（当前是 DSH 沙箱；换普通 PowerShell 窗口）
- `FLASH ERROR: No ST-Link probe could examine the STM32F030 target...`（F030 探针选择失败；详见第 15 节）

**原因**：默认执行策略拦截未签名 `.ps1`（本机全部 Undefined → Restricted）；不在 kit 根目录；漏了必填参数；`-Method esptool` 缺 `-Port`/`-Firmware`；`-Firmware` 和 `-Method pio` 混用；ESP-IDF 工程路径含中文；或在 DSH 沙箱里做 ESP-IDF 构建。

**修复**
1. 用 `.\mcu.cmd` 代替 `.\mcu.ps1`。它只对本次进程 `Bypass`，不修改系统策略。必要时手工：

```powershell
powershell -ExecutionPolicy Bypass -File .\mcu.ps1 detect
```

2. 不要永久设 `Set-ExecutionPolicy Bypass`；如确实要允许本地脚本，可选 `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`（本 kit 不要求）。
3. 先 `cd` 到含 `mcu.ps1`/`mcu.cmd` 的 kit 根目录；用 `.\mcu.cmd help` 看参数。
4. 参数规则：`-Target` 必填且只能是 `esp32`/`stm32`；`detect`/`doctor` 不带参数；`-Port` 用于 ESP32 flash/monitor、STM32 monitor，STM32 flash 不需要；`-Method` 对 ESP32 只能是 `pio`/`esptool`，对 STM32 只能是 `pio`/`openocd`/`pyocd`；`-Method esptool` 必须配 `-Firmware` 和 `-Port`；`-Firmware` 只用于直刷后端（ESP32 的 `esptool`、STM32 的 `openocd`（默认）或 `pyocd`），`-Method pio` 不能带 `-Firmware`；STM32 的 `-Firmware` 限 `.bin`/`.elf`/`.hex`。
5. 若 `.\mcu.cmd` 提示找不到 `powershell.exe`：确认系统里有 Windows PowerShell 5.1；本机正常。

**诊断**

```powershell
.\mcu.cmd help
.\mcu.cmd doctor
Get-ExecutionPolicy -List
```

---

## 15. 多个 ST-Link / F030 烧录用错探针

**症状**：F030 烧录时 OpenOCD 报 `Failed to read memory at 0x40015808`、`Execution of event examine-end failed`、target examination 失败，或明显操作到了另一块板子；`pyocd list` 里同时有两个 `STM32 STLink`。

**原因**：OpenOCD 的 ST-Link 驱动在多探针时默认选第一个适配器。本机同时连接：
- Nucleo 板载 ST-Link V2-1（`0483:374B`，唯一 ID `066CFF343339415043225136`，VCP COM8）→ STM32F030R8；
- 独立 ST-Link V2（`0483:3748`，唯一 ID `37FF71064E57343676BF1443`）→ STM32F103。
不带 `adapter serial` 的 `board/st_nucleo_f0.cfg` 默认选中 F103 的探针，于是用 `stm32f0x` 目标去访问 F103，出现上面的读内存/校验失败。

**修复**

1. **F030 用默认 `-Method pio`**（不要用 `-Method openocd` / `pyocd`）：

```powershell
.\mcu.cmd flash -Target stm32 -Project examples\stm32f030r8-blink
```

   示例的 `platformio.ini` 把 upload 步骤换成了 `tools\flash-stm32f030.ps1`：它用 `python tools\pyocd_shim.py list` 列出所有 ST-Link，对每个候选用 `board/st_nucleo_f0.cfg` + `-c "adapter serial <id>"` 试 `init; shutdown`，选到能完成 F030 target examination 的探针后再 `program ... verify reset`。实测先试到 `066CFF343339415043225136` 并成功。
2. 需要强制指定探针时，设环境变量 `MCU_STLINK_SERIAL=066CFF343339415043225136`，或直接运行脚本加 `-Probe <serial>`（多个同型号 Nucleo 时有用）。
3. 手工 OpenOCD 的命令必须把 `-c "adapter serial <id>"` 放在 `-f board/st_nucleo_f0.cfg` **之后**、`init` 之前：

```powershell
$ocd = "$env:USERPROFILE\.platformio\packages\tool-openocd\bin\openocd.exe"
$sc  = "$env:USERPROFILE\.platformio\packages\tool-openocd\openocd\scripts"
& $ocd -s $sc -f board/st_nucleo_f0.cfg -c "adapter serial 066CFF343339415043225136" `
  -c "program {examples/stm32f030r8-blink/.pio/build/nucleo_f030r8/firmware.elf} verify reset; shutdown"
```

   （上面的相对路径按实际 shell 目录调整；更推荐用 `mcu.cmd flash`。）
4. **F103**：此前（双探针、F103 BOOT0=0 时）默认 `mcu.cmd flash -Target stm32` 复测成功（OpenOCD 默认选到 F103 的 ST-Link），F030 接入后没有影响 F103；本轮 F103 改用 UART bootloader，未重测 ST-Link 默认烧录。若换 USB 口后 F103 也选错探针，最稳的是先拔掉另一个 ST-Link；或在手工 OpenOCD 命令里用 `-c "adapter serial 37FF71064E57343676BF1443"`（`interface/stlink.cfg` + `target/stm32f1x.cfg` + `reset_config none`），不要用 F030 的 `board/st_nucleo_f0.cfg`。
5. **不要**用 `-Method pyocd` 烧 F030（pyOCD 没有内置 F030 目标；`pyocd list` 里 `stm32f030r8tx` 带 ✖），也不要用 `-Method openocd`（CLI 直刷分支按 F103 的 `target/stm32f1x.cfg` 硬编码）。
6. 确认芯片/探针对应关系：

```powershell
.\mcu.cmd detect
python tools\pyocd_shim.py list
```

   本机正常时两条 ST-Link：`066CFF343339415043225136` 对应 `NUCLEO-F030R8`（target `stm32f030r8tx`，✖ = pyOCD 没有该目标 pack，不影响 OpenOCD），`37FF71064E57343676BF1443` 对应 F103（target `n/a`）。

---

## 16. STM32F103 UART bootloader 烧录与 VTOR

**症状**
- `.\mcu.cmd flash -Target stm32 -Env f103-serial -Port COM9` 报 `Failed to init device, timeout`、`Failed to resend init to device` 或初始化失败。
- UART bootloader 报告写出成功并 `Starting execution...`，但 `monitor` 只看到启动 banner/没有持续的 `LED ON/LED OFF`，LED 也不按 500ms 翻转；此时 `stm32flash` 往往还能连上。
- 烧录后按复位/重新上电，app 不运行（回到系统 bootloader）。

**原因**
- UART bootloader 路线需要：复位时 **BOOT0=1**（系统 bootloader），CH340 的 TX/RX 接 F103 的 **PA9/PA10**，且串口没有被 monitor 占用。`stm32flash` 不能把 BOOT0=0 的板子拉进 bootloader，也不会自动复位进 bootloader。
- **VTOR/向量表**：F103 从系统 bootloader 启动时，`0x00000000` 映射/异常向量表仍在系统存储区；GO 跳到应用后不会自动切回应用 Flash。应用调用 `HAL_Init()` 打开 SysTick 后，第一次中断会按旧向量表跳回 bootloader，因此表现为“应用没有持续运行、bootloader 仍响应”。这和串口波特率、接线无关。
- `BOOT0=1` 时 `stm32flash -g`（PlatformIO 的 serial flash 自动执行）会立即启动一次应用；按复位/断电会再次进入 bootloader，这是启动模式，不是烧录失败。

**修复**
1. 确认 `BOOT0=1`、CH340 接 PA9/PA10、`COM9` 没被占用；关掉 monitor 后执行：

```powershell
.\mcu.cmd flash -Target stm32 -Env f103-serial -Port COM9
.\mcu.cmd monitor -Target stm32 -Port COM9 -Baud 115200
```

   实测 `flash` 输出 `Wrote ... 0x08000980 (100.00%) Done.`、`Starting execution at address 0x08000000... done.`、`f103-serial SUCCESS`（2.31 s），随后 monitor 输出连续 `LED ON/OFF`。
2. 应用在 `HAL_Init()`/开中断**之前**设置向量表（当前 `examples\stm32-blink\src\main.c` 已包含）：

```c
SCB->VTOR = FLASH_BASE;
__DSB();
__ISB();
HAL_Init();
```

   ST-Link 正常复位启动时该设置同样安全（FLASH_BASE = `0x08000000`）。
3. 若仍没有输出，先用最小 direct-register UART 程序（不调用 HAL）确认 CH340/PA9/PA10 和 bootloader 的 GO 能工作，再逐步加 `HAL_Init`/SysTick；本轮就是这样定位到 VTOR/SysTick 问题。也检查 `-Port` 是否指向 CH340（COM9），以及 monitor 是否打开过晚（banner 只打印一次）。
4. 想让 F103 **上电直接运行**：把 BOOT0 切回 0 再复位；或者接 ST-Link 用默认 `.\mcu.cmd flash -Target stm32`。UART bootloader 路线不用于整片备份恢复，恢复仍用 ST-Link + OpenOCD，见 [stm32.md](stm32.md) §9。
5. 证据：[`stm32f103-serial-flash.log`](evidence/stm32f103-serial-flash.log)、[`stm32f103-serial.log`](evidence/stm32f103-serial.log)、[`stm32f103-build-uart.log`](evidence/stm32f103-build-uart.log)、[`stm32f103-detect-com9.txt`](evidence/stm32f103-detect-com9.txt)。

---

## 附：pyOCD commander 的文件路径陷阱

**症状**：用 commander 的 `savemem`/`loadmem` 读写文件时，`mcu-terminal\backups\x.bin` 被写成当前目录下的 `mcu-terminalbackupsx.bin`，或提示找不到文件。

**原因**：pyOCD commander 把 `-c` 字符串里的反斜杠当转义符（本机实测）。

**修复**：文件名用正斜杠，并把整个命令放在双引号里：

```powershell
python tools\pyocd_shim.py commander -t stm32f103rc -c "savemem 0x08000000 0x10000 mcu-terminal/backups/stm32-64k.bin"
Get-FileHash mcu-terminal\backups\stm32-64k.bin -Algorithm SHA256
```

落盘后核对文件大小和 SHA256，再确认备份可用。若内核状态不确定，先 `python tools\pyocd_shim.py commander -t stm32f103rc -M attach -c "status"`；显示 Halted 时用 `python tools\pyocd_shim.py reset -t stm32f103rc` 恢复运行。

---

**相关文档**：[route.md](route.md)（学习路线）· [stm32f030.md](stm32f030.md)（NUCLEO-F030R8 实测流程）· [stm32.md](stm32.md)（STM32F103 实测流程）· [esp32.md](esp32.md)（ESP32 流程）
