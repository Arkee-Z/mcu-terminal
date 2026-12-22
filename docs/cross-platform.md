# 跨平台 CLI（Windows / Linux / macOS）

本 kit 统一使用 Python CLI（`mcu.py`；Windows `python mcu.py`，Linux/macOS `python3 mcu.py`）作为命令入口，支持 Windows / Linux / macOS。旧的 `mcu.cmd` / `mcu.ps1` 保留用于兼容，不再作为文档入口。macOS 的实测汇总、端口和 ST-Link V2-1 自动修复见 [macos.md](macos.md)。

## 文件与作用

| 文件 | 作用 |
|---|---|
| [`mcu.py`](../mcu.py) | 跨平台主 CLI：`doctor` / `detect` / `build` / `flash` / `monitor` / `clean` / `help` |
| [`mcu.sh`](../mcu.sh) | 可选 POSIX 薄包装：找到 `python3`（或 `python`）后执行 `mcu.py`；文档统一使用 `python3 mcu.py` |
| [`tools/mcu_lib.py`](../tools/mcu_lib.py) | 共享工具：pyserial 枚举、pyOCD 输出解析、OpenOCD 定位、`platformio.ini` 环境解析、F030 探针选择 |
| [`install_toolchain.py`](../install_toolchain.py) | 跨平台工具链安装器：Python 包 + PlatformIO 平台/框架/工具链 |
| [`install-toolchain.sh`](../install-toolchain.sh) / [`install-toolchain.cmd`](../install-toolchain.cmd) | 可选安装器包装；文档统一使用 `python install_toolchain.py` |
| [`examples/stm32f030r8-blink/tools/flash_stm32f030.py`](../examples/stm32f030r8-blink/tools/flash_stm32f030.py) | NUCLEO-F030R8 的跨平台烧录 helper（OpenOCD + ST-Link 自动选探针） |

旧 [`mcu.ps1`](../mcu.ps1)、[`mcu.cmd`](../mcu.cmd)、F030 的 [`flash-stm32f030.ps1`](../examples/stm32f030r8-blink/tools/flash-stm32f030.ps1) 以及 [`platformio.ini`](../examples/stm32f030r8-blink/platformio.ini) 均保留用于兼容；新的 Python CLI 文档不依赖这些 Windows 专用入口。

## 一键安装工具链（推荐）

先安装 Python 3.9+（Windows 用 python.org 安装器；Debian/Ubuntu 可 `sudo apt install python3 python3-pip python3-venv`；macOS 用 python.org 或 Homebrew），然后在 kit 根目录运行：

```powershell
# Windows
python install_toolchain.py
```

```sh
# Linux / macOS
python3 install_toolchain.py
```

> `install-toolchain.sh` / `install-toolchain.cmd` 是保留的可选包装；文档统一使用 Python 入口。

安装器会：

1. 检查（默认只在缺失时安装）`platformio`、`pyserial`、`esptool`、`pyocd`；`--upgrade` 可强制更新。
2. 对 `examples/esp32-blink`（`esp32dev`、`esp32dev-arduino`）、`examples/stm32-blink`（`bluepill_f103c8`、`f103-serial`）、`examples/stm32f030r8-blink`（`nucleo_f030r8`）逐个执行 `python -m platformio pkg install -d <project> -e <env>`，安装平台、框架、编译工具链和 OpenOCD/stm32flash 等。
3. 运行 `python mcu.py doctor` 验收。
4. 打印各系统 USB 驱动/权限提示；**不会自动安装驱动**。

常用选项：

- `--dry-run`：只打印命令，不安装。
- `--skip-arduino`：跳过 ESP32 Arduino env。PlatformIO 平台还声明了 Arduino 非必需的 `toolchain-riscv32-esp`（约 933MB）；跳过它可以避免这次下载。
- `--skip-pip` / `--skip-platforms`：只安装其中一部分。
- `--user`：给 pip 加 `--user`；`--upgrade`：升级所有必需 Python 包；`--no-verify`：跳过 doctor。
- 若 pip 遇到 PEP 668 或权限错误，脚本会提示改用虚拟环境或 `--user`，不会自动加 `--break-system-packages`。

也可以手动安装依赖：

- Python 3（Linux/macOS 用 `python3`；Windows 若只有 `python` 也可）
- PlatformIO Core：`python -m pip install -U platformio`（或已有 `pio` 命令）
- `pyserial`：`detect`/串口提示需要；`python -m pip install -U pyserial`
- 可选：`esptool`（`-Method esptool` 直刷）、`pyocd`（探针列表 / pyOCD 备用）、OpenOCD（ST-Link 烧录；PlatformIO 的 `tool-openocd` 包通常随 STM32 env 安装，也可系统安装）
- macOS 的 ST-Link V2-1 USB configuration 自动修复使用 `pyusb`；它通常随 `pyocd` 一起安装

CLI 和安装脚本不需要 PowerShell。

## 快速使用

Windows（`python mcu.py ...`）：

```powershell
python mcu.py doctor
python mcu.py detect
python mcu.py build -Target stm32
python mcu.py flash -Target stm32
python mcu.py flash -Target stm32 -Project examples\stm32f030r8-blink
python mcu.py monitor -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink -Env esp32dev-arduino
```

Linux / macOS：

```sh
python3 mcu.py doctor
python3 mcu.py detect
python3 mcu.py build -Target stm32
python3 mcu.py flash -Target stm32
python3 mcu.py flash -Target stm32 -Project examples/stm32f030r8-blink
python3 mcu.py monitor -Target esp32 -Port /dev/ttyUSB0 -Project ~/mcu/esp32-blink -Env esp32dev-arduino
# 等价：python3 mcu.py ...
```

端口使用操作系统实际名称，`detect` 会列出：

- Windows：`COM7`、`COM8`、`COM9` ...
- Linux：`/dev/ttyUSB0`、`/dev/ttyACM0` ...
- macOS：`/dev/cu.usbserial-*`、`/dev/cu.wchusbserial*`、`/dev/cu.usbmodem*` ...

`-Target` 等选项也接受小写别名 `--target`、`--project`、`--env`、`--port`、`--method`、`--firmware`、`--address`、`--mcu`、`--baud`。

## 各板子的路径

### ESP32

与原来的 PlatformIO 流程相同，只是入口换成 Python：

```sh
# ESP-IDF（默认 env）
python3 mcu.py build -Target esp32 -Project ~/mcu/esp32-blink
python3 mcu.py flash -Target esp32 -Port /dev/ttyUSB0 -Project ~/mcu/esp32-blink
python3 mcu.py monitor -Target esp32 -Port /dev/ttyUSB0 -Project ~/mcu/esp32-blink -Baud 115200

# Arduino env
python3 mcu.py build -Target esp32 -Project ~/mcu/esp32-blink -Env esp32dev-arduino
python3 mcu.py flash -Target esp32 -Port /dev/ttyUSB0 -Project ~/mcu/esp32-blink -Env esp32dev-arduino
```

- ESP-IDF 在 Windows 上的 CMake/中文路径保护仍在 `mcu.py` 中生效（仅 Windows）；Linux/macOS 不受该 Windows CP936 问题限制。
- Arduino env 用 SCons；`mcu.py` 不阻止它在受限终端内构建。
- `-Method esptool` 直刷需要 `esptool`：
  ```sh
  python3 mcu.py flash -Target esp32 -Port /dev/ttyUSB0 -Method esptool -Firmware merged-arduino.bin -Address 0x0
  ```

### STM32F103

```sh
# 默认 ST-Link + PlatformIO/OpenOCD
python3 mcu.py build -Target stm32
python3 mcu.py flash -Target stm32

# UART bootloader（f103-serial；BOOT0=1，CH340 接 PA9/PA10）
python3 mcu.py flash -Target stm32 -Env f103-serial -Port /dev/ttyUSB0
python3 mcu.py monitor -Target stm32 -Port /dev/ttyUSB0 -Baud 115200

# 直接 OpenOCD / 指定镜像（F103 专用）
python3 mcu.py flash -Target stm32 -Method openocd -Firmware firmware.elf
python3 mcu.py flash -Target stm32 -Method openocd -Firmware backup.bin -Address 0x08000000
```

`-Method openocd` 和 `-Method pyocd` 仍按原 CLI 的 F103 行为实现；F030 请使用下面的默认路径。

### STM32F030R8（NUCLEO-F030R8）

现有 `platformio.ini` 的 `upload_command` 是为 Windows 的 PowerShell helper 写的，Linux/macOS 不能直接用 `pio run -t upload`。`mcu.py` 的 `flash` 会：

1. 用 PlatformIO 构建选定的 env（`nucleo_f030r8`）；
2. 不调用 `upload_command`，而是调用 [`flash_stm32f030.py`](../examples/stm32f030r8-blink/tools/flash_stm32f030.py)；
3. 用 `pyocd list` 找出所有 ST-Link，逐个用 OpenOCD `board/st_nucleo_f0.cfg` + `adapter serial` 检查，再烧录并校验。

```sh
python3 mcu.py flash -Target stm32 -Project examples/stm32f030r8-blink
# 多探针时强制指定 Nucleo 的 ST-Link：
python3 mcu.py flash -Target stm32 -Project examples/stm32f030r8-blink -Probe 066CFF343339415043225136
# 也可以先 build，再直接运行 Python helper：
python3 mcu.py build -Target stm32 -Project examples/stm32f030r8-blink
python3 examples/stm32f030r8-blink/tools/flash_stm32f030.py -Elf examples/stm32f030r8-blink/.pio/build/nucleo_f030r8/firmware.elf
```

`-Probe` 或环境变量 `MCU_STLINK_SERIAL` 可覆盖自动选择。`mcu.py` 不支持 F030 的 `-Method openocd` / `-Method pyocd`（与原 CLI 的限制一致）；整片恢复请继续使用 `backups/README.md` 中的显式探针 OpenOCD 命令。

Windows 上原有命令保持不变：

```powershell
python mcu.py flash -Target stm32 -Project examples\stm32f030r8-blink
```

它仍通过原 `flash-stm32f030.ps1` 完成自动选探针。

## 平台差异与限制

- **Windows**：ESP-IDF 仍需普通终端 + ASCII 工程路径；`mcu.py` 会做同样的提前检查。Arduino/SCons 不受此限制。
- **Linux**：需要给当前用户串口权限（例如加入 `dialout` 组后重新登录），ST-Link/pyOCD 可能需要 udev 规则；否则 OpenOCD/pyOCD 会找不到探针或串口。具体规则以发行版/OpenOCD 包为准。
- **macOS**：串口通常是 `/dev/cu.*`；CP210x/CH340 可能需要额外驱动；ST-Link 通过 libusb/系统驱动访问。`mcu.py detect` 会过滤 `hwid == n/a` 的虚拟/蓝牙/音频端口（如 `/dev/cu.debug-console`、`/dev/cu.Bluetooth-Incoming-Port`）；如果你确实要使用一个没有 USB VID/PID 的串口设备，直接显式传 `-Port`。
- **macOS 可执行位**：正常 `git clone` 会保留 `mcu.sh` / `install-toolchain.sh` / Python helper 的 `100755` 权限。若通过 zip、网盘或某些同步工具拷贝后出现 `Permission denied`，执行：`chmod +x mcu.sh install-toolchain.sh install_toolchain.py examples/stm32f030r8-blink/tools/flash_stm32f030.py`。
- **WSL**：WSL 不直接继承 Windows 的 COM 口；要烧录硬件需要 `usbipd-win` 等 USB 直通，或直接在 Windows 宿主上运行 CLI。WSL 更适合做构建。
- **PyOCD 的 F103 目标**：仍是 `stm32f103rc`（256KB/2KB 页）；`mcu.py` 不改变这个限制，整片恢复用 PlatformIO/OpenOCD。
- **F030 直刷限制**：`mcu.py` 只通过默认 pio 路径调用 Python helper；`-Method openocd`/`pyocd` 会报错。
- **旧版 Windows 专用文件**：`mcu.cmd`、`mcu.ps1`、F030 的 PowerShell `upload_command` 仍存在但只作历史兼容；`mcu.py` 是统一入口，不依赖它们，也不会删除它们。

## 实际测试范围（2026-12-21 / 2026-12-22）

### macOS（Apple Silicon，2026-12-22）

在 macOS 27.2.1（Darwin 27.2.0 arm64）、Python 3.14.6、PlatformIO 6.2.0、`ststm32` 20.0.0 上，用独立 ST-Link V2 对 STM32F103 验证：

- `python3 mcu.py doctor`、`python3 mcu.py detect`：通过；检测到 ST-Link `37FF...`。修复了 `/dev/cu.debug-console` 等 `hwid == n/a` 虚拟端口被误列为 USB 串口的问题。
- `python3 mcu.py build -Target stm32`：首次 5.14 s，复测 0.34 s；RAM 116/20480 B、Flash 2156/65536 B。
- `python3 mcu.py flash -Target stm32`：首次 32.56 s（自动安装 PlatformIO 的 tool-openocd 等包），复测 1.11 s；`** Verified OK **`。
- `python3 mcu.py flash -Target stm32 -Method openocd -Firmware ...`：通过；`STLINK V2J37S7`、`device id = 0x00006410`、`flash size = 64 KiB`。
- `python3 tools/pyocd_shim.py commander ... read32 0x4001100C`：7 次读数在 `0x00000000` / `0x00002000` 交替，证明 blink 在运行。
- `python3 install_toolchain.py`：退出码 0，各 env 均 up-to-date，doctor 通过。

USB-TTL（CH340，`/dev/cu.usbserial-10`，BOOT0=1）阶段：

- `python3 mcu.py detect`：正确识别 `/dev/cu.usbserial-10`；虚拟端口仍被过滤。
- `python3 mcu.py flash -Target stm32 -Env f103-serial -Port /dev/cu.usbserial-10`：stm32flash 0.7 通过 `serial_posix` 烧录，首次 2.61 s、捕获复测 1.40 s；`Device ID: 0x0410`、`Wrote address 0x08000980 (100.00%) Done.`、`Starting execution`。
- 串口 115200 8N1 输出 `LED ON`/`LED OFF`；`python3 mcu.py monitor -Target stm32 -Port /dev/cu.usbserial-10 -Baud 115200` 交互式通过。
- 本机 DTR 脉冲可在 BOOT0=1 时复位进入系统 bootloader；其他转接板可能需要手动复位。

ESP32（CP2102，`/dev/cu.usbserial-0001`）阶段：

- `python3 mcu.py detect`：识别 CP2102 `/dev/cu.usbserial-0001`；虚拟端口仍被过滤。
- ESP-IDF（默认 env）：`build -Target esp32` 首次 169.80 s；PlatformIO 上传 57.14 s；串口启动日志 + `LED ON`/`LED OFF`；交互式 monitor 通过。RAM 13692/327680 B、Flash 147405/1048576 B。
- Arduino env：`build -Target esp32 -Env esp32dev-arduino` 5.18 s；上传 6.10 s；串口 banner + LED；交互式 monitor 通过。RAM 23208/327680 B、Flash 287581/1310720 B。
- esptool 直刷：`merged-idf.bin`（213488 B）与 `merged-arduino.bin`（357120 B）在 0x0 均校验通过；日志见各 `macos-esp32-*.log`。
- 本次 kit 路径是 ASCII，ESP-IDF 可直接在 kit 内构建；macOS 未测试非 ASCII 路径。

NUCLEO-F030R8（板载 ST-Link V2-1，`/dev/cu.usbmodem103`）阶段：

- **macOS ST-Link V2-1 USB configuration 问题**：刚接入时 ioreg 能看到 `0483:374b`，但没有 VCP/探针，pyusb 报 `Configuration not set`，OpenOCD 报 `claim interface failed`；对未配置的 ST-Link 执行 `set_configuration(0)` → `set_configuration(1)` 后，VCP 和探针出现。已在 `tools/mcu_lib.py` 加入 `ensure_macos_stlink_usb_configuration()` 自动修复，并在 `mcu.py` 的 detect/flash/monitor 和 F030 helper 中调用。
- `python3 mcu.py detect`：自动修复后显示 `/dev/cu.usbmodem103` + `NUCLEO-F030R8` 探针；人为清除 configuration 后复测，一次 `detect` 内恢复，日志 `macos-stlink-auto-repair.log`。
- `python3 mcu.py build -Target stm32 -Project examples/stm32f030r8-blink`：1.84 s；RAM 180/8192 B、Flash 3100/65536 B。
- `python3 mcu.py flash -Target stm32 -Project examples/stm32f030r8-blink`：跨平台 Python/OpenOCD helper 自动选中 ST-Link `066C...`，`device id = 0x20006440`、`flash size = 64 KiB`、`** Verified OK **`；不调用 Windows PowerShell upload_command。
- VCP 串口 115200 输出 banner + `LED ON`/`LED OFF`；交互式 `monitor` 通过。
- 已知社区报告 macOS Tahoe / Apple Silicon 的 USB-C 与 ST-Link V2-1 可能存在枚举不稳定；如反复出现，可尝试经 USB 2.0 hub + USB-C→USB-A 转接（本机未验证）。

完整记录见 [evidence/macos-stm32f103-verification.md](evidence/macos-stm32f103-verification.md)、[evidence/macos-esp32-verification.md](evidence/macos-esp32-verification.md) 与 [evidence/macos-f030-verification.md](evidence/macos-f030-verification.md)。

未验证：`-Method pyocd` 直刷、F030 备份恢复、USB 2.0 hub 规避方案。

### Windows（2026-12-21）

本次新增后在本机（Windows 11，Python 3.15.2，PlatformIO 6.2.0）验证：

- `mcu.py doctor`、`detect`：正常识别 COM7（ESP32）、COM8（F030 VCP）、两个 ST-Link。
- 构建：STM32F103、STM32F030R8、ESP32 Arduino env 均通过。
- 烧录：F103 默认 ST-Link（PlatformIO）通过；F103 `-Method openocd -Firmware` 通过；F030 默认路径（Python helper 自动选到 Nucleo ST-Link `066C...`）通过，独立运行 `flash_stm32f030.py` 也通过；ESP32 Arduino env 的 PlatformIO 上传和 esptool 合并镜像直刷均通过。
- 串口/monitor：F030（COM8）、ESP32 Arduino（COM7）通过。
- `python3 mcu.py` 在 WSL（Arch Linux，Python 3.14，无 PlatformIO）验证 `help`、`doctor`、`detect` 与 F030 helper `--help`；WSL 未安装 PlatformIO，未做完整 Linux 构建/烧录。
- 安装器：Windows 上执行 `python install_toolchain.py --dry-run`、完整 `python install_toolchain.py`（各 env 均 up-to-date，验收通过）；WSL 上执行 `python3 install_toolchain.py --dry-run --skip-arduino`（因无 pip/PlatformIO，只验证了命令规划与 POSIX 入口，未实际安装工具链）。

**原生 Linux 的完整 build/flash/monitor 仍未验证**；macOS 已验证 STM32F103 的 ST-Link（build/flash/直接 OpenOCD/SWD）与 USB-TTL（UART bootloader/串口/monitor）两条路径、ESP32（ESP-IDF/Arduino 构建/上传/串口/monitor 及 esptool 合并镜像直刷）、NUCLEO-F030R8（构建/自动选探针烧录/串口/monitor）和安装器。Linux/macOS 首次使用仍需安装工具链并确认 udev/串口权限。
