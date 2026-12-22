# ESP32 / STM32 纯终端路线

GitHub：<https://github.com/Arkee-Z/mcu-terminal>（public；原始固件 `.bin` 备份不入库，见 [backups/README.md](backups/README.md)）

不打开 IDE：在终端里完成「写代码 → 编译 → 烧录 → 串口监视」。这个目录是一套可直接运行的嵌入式纯终端工作台：

- **统一入口（Python CLI）**：Windows 用 `python mcu.py ...`，Linux/macOS 用 `python3 mcu.py ...`；见 [跨平台 CLI 文档](docs/cross-platform.md) 与 [macOS 实测](docs/macos.md)。`mcu.cmd` / `mcu.ps1` 仅作为旧入口保留（兼容历史调用，不再作为本文档入口）；`mcu.sh` 是 `python3 mcu.py` 的可选薄包装。
- **跨平台胶水**：[`mcu.py`](mcu.py) + [`tools/mcu_lib.py`](tools/mcu_lib.py)，以及 NUCLEO-F030R8 的跨平台烧录 helper [`flash_stm32f030.py`](examples/stm32f030r8-blink/tools/flash_stm32f030.py)（自动选 ST-Link 探针）
- **工具链安装**：[`install_toolchain.py`](install_toolchain.py)（安装 Python 包、PlatformIO 平台/框架/工具链）；`install-toolchain.sh` / `.cmd` 是保留的可选包装
- **三个示例工程**：[`examples/stm32f030r8-blink`](examples/stm32f030r8-blink/)（NUCLEO-F030R8，STM32Cube HAL，板载 VCP 串口）、[`examples/stm32-blink`](examples/stm32-blink/)（STM32F103 中容量板，STM32Cube HAL，USART1 串口输出；支持 ST-Link 和 UART bootloader 两种烧录环境）、[`examples/esp32-blink`](examples/esp32-blink/)（PlatformIO：默认 ESP-IDF env + Arduino env，两个 env 均已实机验证）
- **路线与实操**：[`docs/route.md`](docs/route.md)（从点灯到 RTOS 的分阶段路线）、[`docs/stm32f030.md`](docs/stm32f030.md)、[`docs/stm32.md`](docs/stm32.md)、[`docs/esp32.md`](docs/esp32.md)、[`docs/troubleshooting.md`](docs/troubleshooting.md)
- **macOS 实测汇总**：[`docs/macos.md`](docs/macos.md)（F103 ST-Link/USB-TTL、ESP32 ESP-IDF/Arduino、NUCLEO-F030R8、ST-Link V2-1 自动修复、已知限制）

## 当前验证状态（2026-12-21 / 2026-12-22，Windows + macOS 实测）

| 项目 | 状态 | 说明 |
|---|---|---|
| STM32F103 构建 + 运行 + 串口 | ✅ 完整验证 | ST-Link + PlatformIO/OpenOCD 与 CH340 UART bootloader 两条路径均已实机验证；当前固件通过 `-Env f103-serial -Port COM9` 烧录启动；COM9（USART1 PA9/PA10，115200 8N1）输出 `LED ON/LED OFF`，`monitor` 实测正常；SWD 运行证据见 [stm32.md](docs/stm32.md) §6、串口见 §8 |
| STM32F103 固件备份 / 恢复 | ✅ 已验证 | 64KB 原固件已备份；OpenOCD 恢复后回读 SHA256 完全一致，然后再烧回 blink |
| STM32F030R8（NUCLEO-F030R8）构建 + 烧录 + 运行 | ✅ 完整验证 | 板载 ST-Link V2-1；首次构建 195.43 s（含安装 CubeF0），增量 0.97 s；Flash 3100/65536 B、RAM 180/8192 B；OpenOCD `Verified OK`，COM8（板载 VCP）输出 banner + `LED ON/LED OFF`。见 [stm32f030.md](docs/stm32f030.md) |
| STM32F030R8 备份 / 恢复 | ✅ 已验证 | 64KB 原始测试固件备份；OpenOCD 写回 + 回读 SHA256 一致，然后烧回 blink |
| ESP32 构建（ESP-IDF） | ✅ 已验证 | 全新 ASCII 副本 `C:\mcu\esp32-blink`：首次 **141 s**、增量 4.41 s；产物 `firmware.bin` 147952 B、`merged-idf.bin` 213488 B。kit 中文路径直接构建会被 CLI 快速拦截并提示复制到 ASCII 路径（原因见 [esp32.md](docs/esp32.md) §9.1） |
| ESP32 真机烧录 / 串口 / monitor | ✅ 已验证 | `COM7`（CP210x `10C4:EA60`），`ESP32-D0WD-V3` rev3.1，MAC `f4:2d:c9:71:3b:68`；PlatformIO upload 与 esptool 合并镜像直刷均成功；串口输出 `ESP-IDF blink...` + `LED ON/LED OFF`；交互式 monitor 正常 |
| ESP32 Arduino env | ✅ 已验证（2026-12-21） | `esp32dev-arduino`：Arduino 框架 4.40000.0 + esp32-libs 4.0.0；构建 34.11 s、PlatformIO 上传 12.46 s、串口 banner + `LED ON/OFF`、交互式 monitor、Arduino 合并镜像（357120 B，含 `boot_app0.bin`）esptool 直刷均通过。见 [esp32.md](docs/esp32.md) 与 [esp32-arduino-verification.md](docs/evidence/esp32-arduino-verification.md) |
| STM32F103 串口 monitor | ✅ 已验证（COM9） | 外部 CH340 USB-UART（`1A86:7523`）接 F103 的 PA9/PA10 → **COM9**；示例已加入 USART1（115200 8N1）+ `SCB->VTOR` 修正；`monitor -Target stm32 -Port COM9` 实测输出 `LED ON/LED OFF`。见 [stm32.md](docs/stm32.md) §8 |
| 多 ST-Link 探针 | ✅ F030 自动选择；F103 默认流程已复测 | 2026-12-21 跨平台 CLI 测试时本机同时连接 Nucleo 的 ST-Link V2-1 和 F103 的 ST-Link V2；F030 的跨平台 helper 与原有 `upload_command` 均能选中 Nucleo；F103 默认 PlatformIO 上传通过（顺序变化时见 [troubleshooting.md](docs/troubleshooting.md) §15）。验证时 F103 的 CH340 未连接；macOS USB-TTL 后续验证见 [docs/macos.md](docs/macos.md)。 |
| 统一 Python CLI（`mcu.py`） | ✅ Windows 实测；macOS F103 双路径 + ESP32 + F030 实测；WSL 基础命令已测 | Python CLI 在 Windows 上完成 F103/F030/ESP32 构建、F030 自动选探针烧录、F103 ST-Link/OpenOCD 烧录、ESP32 Arduino 上传与 esptool 直刷、F030/ESP32 monitor；macOS 完成 F103 ST-Link（构建/PlatformIO/直接 OpenOCD/SWD）与 USB-TTL（UART bootloader/串口/monitor）、ESP32 ESP-IDF/Arduino 构建/上传/串口/monitor 和 esptool 合并镜像直刷，以及 NUCLEO-F030R8 构建/自动选探针烧录/串口/monitor；WSL 验证 `python3 mcu.py` 的 `help/doctor/detect`。**原生 Linux 的完整构建/烧录未测**；详见 [docs/cross-platform.md](docs/cross-platform.md) |
| 工具链安装脚本 | ✅ Windows 完整运行；macOS 完整运行；WSL dry-run 已测 | `install_toolchain.py` 检查/安装 Python 包并逐个 env 安装 PlatformIO 平台/框架/工具链；Windows 和 macOS 上全量运行通过（各 env 均 up-to-date，结尾 `mcu.py doctor` 通过）；WSL 只跑了 `python3 install_toolchain.py --dry-run`，未在 Linux 实际安装大工具链 |
| macOS + STM32F103 + ST-Link V2 | ✅ 已验证（2026-12-22） | Apple Silicon macOS 27.2.1；首次构建 5.14 s、复测 0.34 s；PlatformIO 上传（首次自动装 tool-openocd）与直接 OpenOCD 均 `Verified OK`；SWD 7 次采样 `0x0000`/`0x2000` 交替；`python3 install_toolchain.py` 通过。详见 [macos-stm32f103-verification.md](docs/evidence/macos-stm32f103-verification.md) |
| macOS + STM32F103 + USB-TTL | ✅ 已验证（2026-12-22，BOOT0=1） | CH340 `/dev/cu.usbserial-10`；`-Env f103-serial -Port /dev/cu.usbserial-10` 由 stm32flash 烧录（`Device ID: 0x0410`，`Starting execution`，复测 1.40 s）；串口 115200 输出 `LED ON`/`LED OFF`，交互式 `monitor` 通过。详见 [macos-stm32f103-verification.md](docs/evidence/macos-stm32f103-verification.md) |
| macOS + ESP32 | ✅ 已验证（2026-12-22） | CP2102 `/dev/cu.usbserial-0001`；ESP-IDF 首次构建 169.80 s、PlatformIO 上传 57.14 s；Arduino 构建 5.18 s、上传 6.10 s；两个 env 串口 banner + LED 与交互式 monitor 通过；`merged-idf.bin` / `merged-arduino.bin` esptool 直刷校验通过。详见 [macos-esp32-verification.md](docs/evidence/macos-esp32-verification.md) |
| macOS + NUCLEO-F030R8 | ✅ 已验证（2026-12-22） | 板载 ST-Link V2-1（`0483:374B`，ID `066C...`）+ VCP `/dev/cu.usbmodem103`；首次接入遇到 macOS USB configuration 未设置，已在 `mcu_lib.py` 自动修复并在 detect/flash/monitor 中调用；构建 1.84 s；helper 自动选探针 `Verified OK`；banner + LED 串口与 monitor 通过。详见 [macos-f030-verification.md](docs/evidence/macos-f030-verification.md) |

> 最近验证状态（2026-12-22）：macOS 上最后一次连接的是 **NUCLEO-F030R8**（板载 ST-Link V2-1 + VCP `/dev/cu.usbmodem103`），运行 F030 blink；STM32F103 和 ESP32 已分别拔插验证并记录在 [docs/macos.md](docs/macos.md) 与 [docs/evidence/](docs/evidence/README.md)。Windows 侧的测试快照仍保留在表中；换机器/插拔后端口和探针以 `detect` 为准。原始固件备份只在本地 [`backups/`](backups/)（`*.bin` 被 `.gitignore` 排除，**不随公开仓库发布**）；需要还原时，STM32F103 执行 `python mcu.py flash -Target stm32 -Firmware backups\stm32f103rc-64k-original-20261220-225446.bin`（走 OpenOCD，需要 ST-Link，不做 mass erase）；STM32F030R8 的恢复用 [backups/README.md](backups/README.md) 里的显式探针 OpenOCD 命令。**覆盖一块新板子前，请先自己备份。**

## 工具链安装

先确保系统有 Python 3.9+（Windows 可用 python.org 安装器；Debian/Ubuntu 可 `sudo apt install python3 python3-pip python3-venv`；macOS 可用 python.org 或 Homebrew）。然后在 kit 根目录运行：

```powershell
# Windows
python install_toolchain.py
```

```sh
# Linux / macOS
python3 install_toolchain.py
```

> `install-toolchain.sh` / `install-toolchain.cmd` 仍作为可选包装保留；文档统一使用 Python 入口。

脚本会：

- 检查/安装 `platformio`、`pyserial`、`esptool`、`pyocd`（缺失才装；`--upgrade` 可强制更新）
- 对每个示例 env 执行 `python -m platformio pkg install -d <project> -e <env>`，安装 PlatformIO 平台、框架、编译工具链、OpenOCD 等
- 最后运行 `python mcu.py doctor` 做验收
- 打印各系统的串口/USB 驱动提示（**不会自动安装驱动**）

常用选项：

| 选项 | 作用 |
|---|---|
| `--dry-run` | 只打印将执行的命令，不改机器 |
| `--skip-arduino` | 跳过 ESP32 Arduino env（避免平台额外声明的 933MB `toolchain-riscv32-esp` 下载；Arduino 可用时再单独安装） |
| `--skip-pip` | 不装 Python 包，只装 PlatformIO 平台/框架 |
| `--skip-platforms` | 只处理 Python 包，不装 PlatformIO 平台依赖 |
| `--user` | 给 pip 传 `--user`（非管理员/个人环境） |
| `--upgrade` | 用 pip 升级所有必需 Python 包 |
| `--no-verify` | 跳过最后的 `mcu.py doctor` |

Pip 若因系统托管 Python（PEP 668）或权限失败，请改用虚拟环境，或加 `--user`；不要随意使用 `--break-system-packages`。Linux 的 `dialout`/udev、macOS 的 CP210x/CH340 驱动、Windows 的 CP210x/CH340/ST-Link 驱动说明见 [docs/cross-platform.md](docs/cross-platform.md) 和 [docs/troubleshooting.md](docs/troubleshooting.md)。

## 快速上手

在 kit 根目录（`mcu-terminal\`）打开终端（Windows PowerShell/cmd、macOS/Linux shell 均可）；以下先给 Windows 的 `python mcu.py` 示例，macOS/Linux 把 `python` 换成 `python3`（也可用可选的 `mcu.sh`）：

```powershell
python mcu.py doctor                 # 检查 Python / PlatformIO / esptool / pyOCD / OpenOCD / 示例
python mcu.py detect                 # 列出串口和调试探针
python mcu.py build -Target stm32    # 编译 examples\stm32-blink (F103，含 USART1 输出)

# 路线 A（ST-Link + BOOT0=0）：经 SWD 烧录，然后看 CH340 串口
python mcu.py flash -Target stm32
python mcu.py monitor -Target stm32 -Port COM9 -Baud 115200

# 路线 B（UART bootloader：BOOT0 高 + CH340 在 PA9/PA10；本次 F103 验证用的就是这条）
python mcu.py flash   -Target stm32 -Env f103-serial -Port COM9
python mcu.py monitor -Target stm32 -Port COM9 -Baud 115200
```

F103 串口为 **USART1（PA9 TX / PA10 RX，115200 8N1）**，本机经 CH340 接在 **COM9**；`monitor` 输出 `LED ON` / `LED OFF`（启动 banner 只在 app 刚开始运行时打印，打开 monitor 较晚会只看到 LED 行）。UART bootloader 烧录后 app 由 `stm32flash -g` 启动；正常上电运行请把 **BOOT0 切回 0**。

NUCLEO-F030R8（本机板载 VCP 是 `COM8`，烧录会自动选择 Nucleo 的 ST-Link；不需要外接 USB-UART）：

```powershell
python mcu.py build   -Target stm32 -Project examples\stm32f030r8-blink
python mcu.py flash   -Target stm32 -Project examples\stm32f030r8-blink
python mcu.py monitor -Target stm32 -Port COM8 -Project examples\stm32f030r8-blink -Baud 115200
```

ESP32（本机实测 `COM7`，请换成你的 USB-UART 口）：

```powershell
# 在普通终端运行 ESP-IDF（不要用 DSH 沙箱）；ESP-IDF 工程需在纯 ASCII 路径构建
Copy-Item -Recurse examples\esp32-blink C:\mcu\esp32-blink
python mcu.py detect
python mcu.py build   -Target esp32 -Project C:\mcu\esp32-blink
python mcu.py flash   -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink
python mcu.py monitor -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink -Baud 115200

# 也可以直接用已生成的合并镜像直刷（不用重新构建）
python mcu.py flash -Target esp32 -Port COM7 -Method esptool -Firmware examples\esp32-blink\merged-idf.bin -Address 0x0

# Arduino env（已装框架并验证；SCons 构建，不需要普通终端里的 CMake）
python mcu.py build   -Target esp32 -Project C:\mcu\esp32-blink -Env esp32dev-arduino
python mcu.py flash   -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink -Env esp32dev-arduino
python mcu.py monitor -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink -Env esp32dev-arduino -Baud 115200
python mcu.py flash   -Target esp32 -Port COM7 -Method esptool -Firmware examples\esp32-blink\merged-arduino.bin -Address 0x0
```

> 本机 kit 目录含中文（`...\文档\...`）。ESP-IDF 的 CMake 会把中文路径写进 `build.ninja`（GBK），PlatformIO 按 UTF-8 读取会报 `UnicodeDecodeError`；`python mcu.py` 会在普通终端里**快速拦截**并提示复制到 ASCII 路径（`-Project C:\mcu\esp32-blink`）。实测的干净构建、烧录、串口与 monitor 记录在 [docs/evidence/esp32-normal-terminal-verification.md](docs/evidence/esp32-normal-terminal-verification.md)。

> **旧入口说明**：`mcu.cmd` / `mcu.ps1` 是旧版 Windows 入口，文件保留在仓库中以兼容历史调用，但**不再作为文档入口**；`mcu.py` 已包含同样的 ESP-IDF 路径/沙箱保护。`mcu.sh` 是可选的 POSIX 薄包装，等价于 `python3 mcu.py`。

## 统一 Python CLI

统一入口是 `mcu.py`（Windows `python mcu.py`，Linux/macOS `python3 mcu.py`），实现 `doctor` / `detect` / `build` / `flash` / `monitor` / `clean`：

```powershell
# Windows
python mcu.py doctor
python mcu.py build -Target stm32
python mcu.py flash -Target stm32 -Project examples\stm32f030r8-blink
python mcu.py monitor -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink -Env esp32dev-arduino
```

```sh
# Linux / macOS
python3 mcu.py doctor
python3 mcu.py build -Target stm32
python3 mcu.py flash -Target stm32 -Project examples/stm32f030r8-blink
python3 mcu.py monitor -Target esp32 -Port /dev/ttyUSB0 -Project ~/mcu/esp32-blink -Env esp32dev-arduino
```

- 端口用系统实际名称（`COM7` / `/dev/ttyUSB0` / `/dev/cu.*`）；`detect` 会列出。
- **F030**：`mcu.py flash` 用 PlatformIO 构建，再用跨平台 Python helper 自动选 ST-Link；不触发原 Windows PowerShell `upload_command`。旧 `mcu.cmd` 仍走原 PowerShell helper（兼容保留）。
- **macOS ST-Link V2-1**：若 macOS 能看到 `0483:374b` 但 configuration 未设置（无 VCP/无探针），`tools/mcu_lib.py` 会在 detect/flash/monitor 和 F030 helper 中自动执行 USB configuration 0→1 修复；成功时打印 `NOTE: macOS ST-Link USB configuration was unset; re-enabled it.`。详见 [cross-platform.md](docs/cross-platform.md) 与 [macos-f030-verification.md](docs/evidence/macos-f030-verification.md)。
- **ESP-IDF** 的 Windows 中文路径保护保留；Arduino env 用 SCons。`-AllowSandbox` 仍可用于受限 Windows 环境。
- Windows 上实测了 CLI 的 F103/F030/ESP32 构建与烧录、串口/monitor；macOS 上实测了 F103 的 ST-Link 路线（构建、PlatformIO/直接 OpenOCD、SWD）、USB-TTL 路线（BOOT0=1 串口烧录、串口输出、monitor）、ESP32 的 ESP-IDF/Arduino 构建/上传/串口/monitor 与 esptool 合并镜像直刷、NUCLEO-F030R8 的构建/自动选探针烧录/串口/monitor，以及 `install_toolchain.py`；WSL 验证了 `python3 mcu.py` 的 `help/doctor/detect`。**原生 Linux 完整流程仍待验证**；详见 [docs/cross-platform.md](docs/cross-platform.md) 与 [docs/macos.md](docs/macos.md)。

## 命令速查

| 命令 | 作用 |
|---|---|
| `python mcu.py doctor` | 检查 Python 3、PlatformIO、esptool、pyOCD、OpenOCD、示例工程、串口、探针 |
| `python mcu.py detect` | 列出 USB/UART 串口（自动跳过蓝牙口）和 pyOCD 调试探针 |
| `python mcu.py build -Target esp32\|stm32 [-Project <dir>] [-Env <name>]` | 用 PlatformIO 编译；默认工程为 `examples\<target>-blink`。ESP-IDF 工程路径含非 ASCII（如本 kit 的中文路径）时会被快速拦截并提示改用 ASCII 路径 + `-Project` |
| `python mcu.py build -Target stm32 -Project examples\stm32f030r8-blink` | 编译 NUCLEO-F030R8 示例（env `nucleo_f030r8`） |
| `python mcu.py flash -Target stm32 -Project examples\stm32f030r8-blink` | 烧录 NUCLEO-F030R8：PlatformIO 构建后调用跨平台 Python/OpenOCD helper，自动选择能识别 F030 的 ST-Link；不需要 `-Port`；不要用 `-Method openocd`/`-Method pyocd`（未适配） |
| `python mcu.py flash -Target stm32` | F103 默认方式：PlatformIO upload → OpenOCD + ST-Link（可靠，整片安全；需要 ST-Link 且 BOOT0=0 时复位后会直接运行） |
| `python mcu.py flash -Target stm32 -Env f103-serial -Port COM9` | F103 UART bootloader：PlatformIO → `stm32flash`，要求 BOOT0 高 + CH340 在 PA9/PA10；已实测（本次 COM9，2.31 s，输出 `Wrote ... Done` / `Starting execution`）；app 的 `SCB->VTOR` 已修正以支持 bootloader 的 GO 启动 |
| `python mcu.py flash -Target stm32 [-Method openocd] -Firmware <file>` | 直接 OpenOCD 烧录 `.elf/.bin/.hex`；`.bin` 默认地址 `0x08000000`；用于恢复备份 |
| `python mcu.py flash -Target stm32 -Method pyocd` | 有限备用：读寄存器/小 ELF 方便；**不要用于整片恢复或 chip erase** |
| `python mcu.py flash -Target esp32 -Port COMx [-Project <dir>]` | 默认 PlatformIO upload；默认 env 是 ESP-IDF；在普通终端 + ASCII 工程下已验证（本机 COM7） |
| `python mcu.py flash -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink -Env esp32dev-arduino` | Arduino env：PlatformIO upload（bootloader/partitions/`boot_app0.bin`/firmware 自动处理）；实测 12.46 s、Hash verified |
| `python mcu.py flash -Target esp32 -Port COM7 -Method esptool -Firmware examples\esp32-blink\merged-arduino.bin -Address 0x0` | 直刷 Arduino 合并镜像（357120 B，含 `boot_app0.bin`）；实测 3.7 s、Hash verified |
| `python mcu.py flash -Target esp32 -Port COMx -Method esptool -Firmware <merged.bin> -Address 0x0` | 用 esptool 直刷合并镜像（不经过 PlatformIO 构建）；已用 213488 B 合并镜像实机验证（9 s） |
| `python mcu.py monitor -Target esp32\|stm32 -Port COMx [-Baud 115200]` | PlatformIO `device monitor`，**需要交互式终端**；ESP32（COM7，ESP-IDF + Arduino）、NUCLEO-F030R8（COM8，板载 VCP）、STM32F103（COM9，外接 CH340）均已实测；`Ctrl+C` 退出 |
| `python mcu.py clean -Target esp32\|stm32 [-Env <name>]` | 只删 `.pio` 构建产物，不擦芯片；ESP32 默认只清当前 env，清另一个 env 加 `-Env esp32dev-arduino`，或删 `.pio\build` |
| `-AllowSandbox` | 可选开关：在 DSH 沙箱里强行尝试 ESP-IDF 构建（默认会被 CLI 提前拦截并给出说明；当前沙箱里尝试仍会卡住） |

ESP-IDF 工程必须在**纯 ASCII 路径**构建：本 kit 位于 `...\文档\...`，所以推荐先 `Copy-Item -Recurse examples\esp32-blink C:\mcu\esp32-blink`，后续 build/flash/monitor 都加 `-Project C:\mcu\esp32-blink`。Arduino env（`-Env esp32dev-arduino`）用 SCons，不走 CMake，不受这个路径问题影响；本机已装框架并在当前 DSH 终端验证通过（本次仍使用 ASCII 副本 `C:\mcu\esp32-blink`）。首次安装框架/工具链仍需联网。

参数细节：`-Target` 对 build/flash/monitor/clean 必填；`-Port` 用于 ESP32 flash/monitor、STM32 monitor，以及 F103 的 UART bootloader 烧录（`-Env f103-serial`）；`-Env` 覆盖 `platformio.ini` 里的默认 env（F103 默认 `bluepill_f103c8`，UART bootloader 用 `-Env f103-serial`；ESP32 切 Arduino 用 `-Env esp32dev-arduino`；NUCLEO-F030R8 只有一个 env `nucleo_f030r8`）；`-Project` 指向自己的 PlatformIO 工程；`-Method` 见上表；`-Baud` 只影响 monitor；`-Firmware` 只配直刷后端（ESP32 esptool / STM32 openocd，默认；或 STM32 pyocd）；`-Mcu` 只影响 STM32 pyocd（默认 `stm32f103rc`，F030 不适用）。完整帮助：`python mcu.py help`。

**多 ST-Link 探针**：Nucleo 的板载 ST-Link V2-1 和 F103 的独立 ST-Link V2 同时连接时，OpenOCD 默认探针可能选错。`mcu.py` 的 F030 路径用跨平台 helper 逐个试 `adapter serial`，自动选中能识别 STM32F030 的探针；可用环境变量 `MCU_STLINK_SERIAL=<serial>` 覆盖（多个同型号板时）。F103 默认流程依赖 OpenOCD 默认选到的探针；换 USB 口后若选错，请先断开另一个 ST-Link 或参考 [troubleshooting.md](docs/troubleshooting.md) §15。macOS 上的多探针/ST-Link V2-1 USB configuration 自动修复见 [docs/macos.md](docs/macos.md)；实际端口与探针以 `detect` 为准。

## 目录结构

```text
mcu-terminal\
├─ mcu.cmd / mcu.ps1              旧版 Windows 入口（保留兼容；文档不再使用）
├─ mcu.py                         统一入口（Python 3 CLI）
├─ mcu.sh                         可选 POSIX 薄包装（等价 python3 mcu.py）
├─ install_toolchain.py           跨平台工具链安装器（Python 包 + PlatformIO 平台/框架/工具链）
├─ install-toolchain.sh / .cmd    Linux/macOS 与 Windows 薄包装
├─ tools\
│  ├─ mcu_lib.py                  跨平台共享工具（OpenOCD 定位、探针解析、F030 helper）
│  ├─ pyocd_shim.py               pyOCD + prettytable 3.19 兼容包装（不要直接运行 pyocd）
│  ├─ list_serial.py              旧版 mcu.ps1 用的串口枚举（JSON）
│  └─ pio_sandbox\sitecustomize.py  ~/.platformio 不可写时的 PlatformIO 兼容层
├─ examples\
│  ├─ stm32f030r8-blink\          nucleo_f030r8 + STM32Cube HAL + USART2 VCP（已实机验证）
│  │  └─ tools\
│  │     ├─ flash-stm32f030.ps1   Windows 原 upload_command 用（保留）
│  │     └─ flash_stm32f030.py    跨平台 OpenOCD helper（mcu.py 调用；自动选探针）
│  ├─ stm32-blink\                bluepill_f103c8 + STM32Cube HAL + USART1（已实机验证；含 f103-serial env）
│  └─ esp32-blink\                esp32dev = ESP-IDF 默认；esp32dev-arduino = Arduino（均已验证）
├─ backups\                       原始 64KB STM32 Flash（*.bin 仅本地，不入库）+ README + SHA256SUMS
├─ docs\
│  ├─ route.md                    学习/开发路线（阶段 0–9）
│  ├─ cross-platform.md           跨平台 CLI、平台差异、Linux/macOS 使用说明
│  ├─ macos.md                    macOS 实测汇总：三块板子、ST-Link V2-1 自动修复、限制与证据索引
│  ├─ stm32f030.md                NUCLEO-F030R8 纯终端实操（探针选择 + USART2 串口）
│  ├─ stm32.md                    STM32F103 纯终端实操（含真实实测与证据）
│  ├─ esp32.md                    ESP32 纯终端实操（ASCII 路径、构建/烧录/monitor、esptool/BOOT/驱动）
│  ├─ troubleshooting.md           症状 → 原因 → 修复
│  └─ evidence\                    本次验证的关键终端输出与复现材料
├─ .gitignore
└─ README.md
```

## 为什么这样设计

- **PlatformIO 统一编译**：STM32 用 PlatformIO 的 SCons + `stm32cube`；ESP32 默认用 ESP-IDF（CMake/Ninja），Arduino 环境走 SCons。安装 PlatformIO 就已经有 `python -m platformio`，不用额外装 IDE。本次首次构建 F030 时自动安装了 `framework-stm32cubef0`。
- **跨平台 CLI**：`mcu.py` 只用标准库 + pyserial，自行定位 PlatformIO/OpenOCD/端口/探针；不依赖 PowerShell、`cmd.exe`、`C:\mcu` 或 `openocd.exe`。原有 `mcu.ps1`/`mcu.cmd` 不动；F030 的跨平台烧录通过 Python helper 绕过 Windows-only 的 PowerShell upload_command，同时保留 Windows 原流程。
- **STM32 烧录用 PlatformIO**：默认 ST-Link + SWD/OpenOCD，日志里看 `** Verified OK **` 和 `** Resetting Target **`。F103 直接恢复备份走 OpenOCD（`-Method openocd`），按 64KB/1KB 页正确擦写；F030 用自带 `upload_command` 自动选探针后走 OpenOCD `board/st_nucleo_f0.cfg`，备份恢复用 [backups/README.md](backups/README.md) 的显式探针命令。F103 另有 `-Env f103-serial` 的 UART bootloader 路线（PlatformIO → `stm32flash`），不经过 ST-Link；两条路线都保留。
- **F103 的 UART bootloader**：F103 示例同时提供 `[env:f103-serial]`（`upload_protocol = serial`）。要求复位时 `BOOT0=1`（系统 bootloader）且 CH340 接在 PA9/PA10；`flash -Env f103-serial -Port COM9` 会擦写、校验并执行 `stm32flash -g` 启动。**关键坑**：F103 从系统 bootloader 启动时，`0x00000000`/异常向量表仍在系统存储区；bootloader 的 GO 跳到应用后不会自动把 Cortex-M3 的 `VTOR` 切回应用 Flash。如果 app 不设置，`HAL_Init()` 打开 SysTick 后第一次中断就会跑飞/回到 bootloader。示例在 `HAL_Init()` 前执行 `SCB->VTOR = FLASH_BASE`，并用 direct UART 自测确认；ST-Link 正常复位启动时同样安全。正常上电运行仍需把 `BOOT0` 切回 0。
- **多 ST-Link 探针**：Nucleo 的板载 ST-Link V2-1 和 F103 的独立 ST-Link V2 同时连接时，OpenOCD 默认探针可能选错。F030 示例的 `tools\flash-stm32f030.ps1` 会逐个用 `adapter serial` 试到能识别 STM32F030 的探针；`MCU_STLINK_SERIAL` 可覆盖。F103 的 UART bootloader 验证不依赖 ST-Link；macOS 上的多探针选择与 ST-Link V2-1 USB configuration 自动修复见 [docs/macos.md](docs/macos.md)。
- **F030 的串口**：NUCLEO-F030R8 的板载 ST-Link VCP 直接连 USART2（PA2/PA3），因此不需要外接 USB-UART；示例同时打印 `LED ON/LED OFF` 方便验证。
- **F103 的串口**：STM32F103 的 ST-Link V2 没有 VCP，需外接 3.3V USB-UART；本机用 CH340 接 **PA9(TX)/PA10(RX)**，枚举为 **COM9**。示例已加入 USART1 115200 8N1 + `LED ON/LED OFF`；`monitor -Target stm32 -Port COM9` 已实测。`BOOT0` 高时使用 UART bootloader 烧录，`BOOT0=0` 时用 ST-Link 烧录并正常上电运行。
- **pyOCD 只作只读/小 ELF 备用**：pyOCD 0.47.0 内置的 F103 目标只有 `stm32f103rc`（256KB/2KB 页），而本板实测是 64KB/1KB 页；用它整片恢复会失败并留下未擦干净的页。详见 [stm32.md](docs/stm32.md) §7。
- **pyOCD 兼容包装**：本机 pyOCD 0.47.0 + prettytable 3.19.0 会报 `Invalid value for hrules`。`tools\pyocd_shim.py` 只在本进程把旧常量映射成枚举，不改已安装的包。
 - **ESP32 默认 ESP-IDF，Arduino 也可用**：本机已装 `espressif32` 平台、`framework-espidf 6.1.1`、`framework-arduinoespressif32 4.40000.0` + `...-esp32-libs 4.0.0`、xtensa 工具链。ESP-IDF 默认 env 不需要联网，已在普通终端 + ASCII 工程下实测；Arduino env 用 SCons，2026-12-21 在当前 DSH 终端实测构建（34.11 s）、PlatformIO 上传、串口、monitor、合并镜像直刷全部通过。平台 `espressif32@9.0.0` 还把约 933MB 的 `toolchain-riscv32-esp` 声明为 Arduino 非可选包（`esp32dev` 不用），本机验证时跳过；详见 [esp32.md](docs/esp32.md) §2 与 [esp32-arduino-verification.md](docs/evidence/esp32-arduino-verification.md) §4。
- **ESP32 中文路径保护**：kit 路径含中文，CMake 生成的 `build.ninja` 会带 GBK 字节，而 PlatformIO 的 ESP-IDF builder 按严格 UTF-8 读取（`0xce`/`UnicodeDecodeError`）。`mcu.py` 检测到 ESP-IDF + 非 ASCII 工程路径时会**快速失败**并给出复制到 ASCII 路径的命令；实测用 `C:\mcu\esp32-blink` 成功。Arduino env 不受此问题影响。
- **DSH 沙箱兼容**：若 `~/.platformio` 不可写，`mcu.py` 会自动启用 `tools\pio_sandbox`，把 PlatformIO 缓存重定向到 `.pio-state\` 并屏蔽包锁文件；普通终端不会启用。注意：ESP-IDF 的 CMake/Ninja 在 DSH 沙箱中无法启动 `cmd.exe`，所以 ESP32 构建需在沙箱外运行；`mcu.py` 会在默认 ESP-IDF 构建前直接拦截并提示，避免卡死。
- **备份优先**：覆盖 STM32 前已把原始 64KB Flash 备份到 `backups\`（F103 与 F030 各一份），并实测可完整恢复。任何整片擦除/option bytes 操作都不在本流程内。原始固件 `.bin` 含厂商演示/测试程序，**不提交到公开 GitHub 仓库**；仓库只保留哈希与说明。

## 路线与文档

| 文档 | 内容 |
|---|---|
| [docs/route.md](docs/route.md) | 阶段 0 环境与第一性原理 → 1 Blink → 2 UART → 3 GPIO 输入 → 4 定时器/PWM → 5 ADC → 6 I2C/SPI → 7 中断 → 8 RTOS → 9 工程化/调试/方向选择；每阶段有目标、练习、命令和“完成标准” |
| [docs/cross-platform.md](docs/cross-platform.md) | 统一 Python CLI（`mcu.py`）、Windows/Linux/macOS 命令、F030 Python helper、平台差异与验证范围 |
| [docs/macos.md](docs/macos.md) | macOS 实测汇总：安装、ST-Link V2-1 USB configuration 自动修复、F103（ST-Link/USB-TTL）、ESP32、NUCLEO-F030R8 的命令与结果、端口/串口、限制和证据索引 |
| [docs/stm32f030.md](docs/stm32f030.md) | NUCLEO-F030R8：板载 ST-Link/VCP、多探针自动选择、build/flash、COM8 串口/monitor、备份恢复、与 F103 的差异 |
| [docs/stm32.md](docs/stm32.md) | STM32F103：工具自检、SWD/CH340 接线、build/flash（ST-Link + UART bootloader）、USART1 monitor、VTOR 坑、SWD 运行证据、pyOCD 限制、备份与恢复、坑位表 |
| [docs/esp32.md](docs/esp32.md) | ESP32 env 选择、ASCII 路径与中文路径保护、构建/烧录/串口/monitor 实测、Arduino 切换、esptool 直刷/合并镜像、BOOT/EN、CP2102/CH340 驱动 |
| [docs/troubleshooting.md](docs/troubleshooting.md) | 无 COM 口/驱动、端口占用、pyOCD hrules、UnicodeDecodeError、ESP32 BOOT、ST-Link、板型选错、烧录/校验、monitor 乱码、`pio` vs `python -m platformio`、沙箱/临时目录、中文/OneDrive 路径、执行策略等 |
| [docs/evidence/README.md](docs/evidence/README.md) | 关键终端输出副本：STM32F103（构建/ST-Link 烧录/SWD/恢复回读/UART 串口与串口烧录）、STM32F030R8（构建/烧录/串口/恢复）、ESP32（ESP-IDF/Arduino 构建/烧录/串口/monitor/合并镜像）、macOS + STM32F103（ST-Link V2 与 USB-TTL）、macOS + ESP32（ESP-IDF/Arduino/esptool）、macOS + NUCLEO-F030R8（ST-Link V2-1/自动选探针/VCP）调查记录 |

STM32F103 实测结论（证据见 [stm32.md](docs/stm32.md) 与 [docs/evidence/README.md](docs/evidence/README.md)）：

- 芯片：`DBGMCU_IDCODE @ 0xE0042000 = 0x00006410`（STM32F10x 中容量），Flash 容量 `@ 0x1FFFF7E0 = 0xFFFF0040` → 64KB；工程按 `bluepill_f103c8` 板级定义构建。**板子不一定是 Blue Pill，不能据此断定是 F103C8T6**；PC13 是常见接法，实物 LED 引脚未核对。
- 构建：当前带 USART1 的版本 Flash `2156 / 65536 B (3.3%)`，RAM `116 / 20480 B (0.6%)`，增量 1.22s；早期仅 blink 版本为 Flash 1192 B / RAM 44 B（首次 4.17s）。`[platformio] default_envs = bluepill_f103c8`，另提供 `f103-serial` env。
- 烧录（ST-Link）：`python mcu.py flash -Target stm32` → OpenOCD 0.12.0，`** Verified OK **`，约 1.9s（PlatformIO 计时，早期 blink 固件）；未 mass erase。2026-12-21 跨平台 CLI 测试：`python mcu.py flash -Target stm32`（当前 UART 固件）和 `python mcu.py flash -Target stm32 -Method openocd -Firmware ...` 均通过；F103 的 CH340 当时未接，因此未重新抓 F103 串口。
- 烧录（UART bootloader，**本轮 F103 验证实际使用**）：`python mcu.py flash -Target stm32 -Env f103-serial -Port COM9` → PlatformIO 调 `stm32flash`，`Wrote ... 100.00% Done`，`Starting execution at address 0x08000000... done.`，2.31s；`BOOT0` 高、CH340 在 PA9/PA10。
- 串口/monitor：COM9（CH340 `1A86:7523`），USART1 `PA9(TX)/PA10(RX)`，115200 8N1；`python mcu.py monitor -Target stm32 -Port COM9 -Baud 115200` 实测输出连续 `LED ON`/`LED OFF`。banner 只在 app 启动瞬间打印一次，打开 monitor 较晚会错过；`stm32f103-serial.log` 记录的是 LED 行。
- UART bootloader 关键修正：示例在 `HAL_Init()` 前设 `SCB->VTOR = FLASH_BASE`；否则 bootloader GO 后 `VTOR`/向量表仍可能指向系统存储区，SysTick 一开就回到 bootloader。修正后串口输出正常；BOOT0 仍为高时上电/复位会回系统 bootloader，正常自启动需把 BOOT0 切回 0。
- 运行证据（早期 ST-Link 版）：`GPIOC->ODR (0x4001100C)` bit13 在 `0x00002000` 与 `0x00000000` 之间交替（7 次采样 @600ms）；`GPIOC_CRH = 0x44244444`（PC13 推挽输出）；内核 Running。
- 备份：`backups\stm32f103rc-64k-original-20261220-225446.bin`，65536 B，SHA256 `9CA0BBC9CB5998E0D352B0F92B7B03D32E4B22AAE415C8BC64DD208BBA1A3650`；恢复后回读哈希一致。恢复命令需要 ST-Link。
- 原固件是 Keil MCBSTM32 的 USB MSD 演示（非生产固件），所以允许覆盖。

STM32F030R8 实测结论（证据见 [stm32f030.md](docs/stm32f030.md) 与 [docs/evidence/README.md](docs/evidence/README.md)）：

- 硬件：NUCLEO-F030R8（STM32F030R8T6，Cortex-M0，64KB/8KB）；板载 ST-Link V2-1（`0483:374B`，唯一 ID `066CFF343339415043225136`），VCP = `COM8`（USART2 = PA2/PA3，115200 8N1）。
- 构建：`build -Target stm32 -Project examples\stm32f030r8-blink`；首次 195.43 s（含自动安装 `framework-stm32cubef0`），增量 0.97 s；Flash `3100/65536 B (4.7%)`、RAM `180/8192 B (2.2%)`。
- 烧录：`flash -Target stm32 -Project examples\stm32f030r8-blink`；自定义 upload 步骤自动选到 Nucleo 探针，OpenOCD `board/st_nucleo_f0.cfg` → `device id = 0x20006440`、`flash size = 64 KiB`、`** Verified OK **`。
- 串口：`monitor -Target stm32 -Port COM8 -Project examples\stm32f030r8-blink` 输出 `STM32F030R8 blink: ...`、`LED ON`/`LED OFF`；`stm32f030-serial.log` 里有完整 banner。
- 备份：`backups\stm32f030r8-64k-original-20261221-002201.bin`（SHA256 `E588684F…C4B6`）；OpenOCD 写回 + 回读 SHA256 一致，后再烧回 blink。原内容为出厂测试固件（非生产）。
- 注意：F030 请用默认 `-Method pio`；`-Method openocd`（CLI 直刷按 F103 硬编码）与 `-Method pyocd`（无 F030 内置目标）不适用。

ESP32 实测结论（证据见 [docs/evidence/esp32-normal-terminal-verification.md](docs/evidence/esp32-normal-terminal-verification.md) 与 [docs/evidence/esp32-arduino-verification.md](docs/evidence/esp32-arduino-verification.md)）：

- 硬件：`COM7`（CP210x `USB VID:PID=10C4:EA60`），`ESP32-D0WD-V3` rev3.1，40MHz 晶振，MAC `f4:2d:c9:71:3b:68`；boot 日志显示 4MB Flash。
- ESP-IDF 构建：ASCII 副本 `C:\mcu\esp32-blink`，`python mcu.py build -Target esp32 -Project C:\mcu\esp32-blink` 全新构建 **141 s**、增量 4.41 s；`firmware.bin` 147952 B、`firmware.elf` 3022172 B、`bootloader.bin` 25904 B、`partitions.bin` 3072 B。
- ESP-IDF 合并镜像：`merge-bin` 生成 213488 B `merged-idf.bin`，SHA256 `2D51C2AB…43C5E3`；已放在 `examples/esp32-blink/merged-idf.bin` 和 `docs/evidence/`。
- ESP-IDF 烧录：PlatformIO upload（`flash -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink`）exit 0（本次 170.8 s）；esptool 合并镜像直刷（`-Method esptool -Firmware merged-idf.bin -Address 0x0`）exit 0（9 s）。两种路径之后串口都输出 `ESP-IDF blink: LED on GPIO2...`、`target=esp32, cores=2`、`LED ON/LED OFF`。
- ESP-IDF monitor：交互式 `python mcu.py monitor -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink` 实测输出完整启动日志和 LED ON/OFF（注意它需要交互式终端；管道/重定向 stdin 会被 PlatformIO 拒绝）。
- **Arduino env（2026-12-21）**：`esp32dev-arduino`（框架 4.40000.0 + esp32-libs 4.0.0）构建 34.11 s、RAM 23208/327680 B、Flash 287613/1310720 B；PlatformIO 上传 12.46 s；合并镜像 `merged-arduino.bin` 357120 B（SHA256 `BDEEDB67…61ECE2`），esptool 直刷 3.7 s；串口、交互式 monitor 均输出 Arduino banner + `LED ON/OFF`。
- 未验证：三块板实物 LED 是否确在对应 GPIO（ESP32 GPIO2、F103 PC13、F030 PA5）；ESP32 Arduino 的 `toolchain-riscv32-esp` 平台包未安装（`esp32dev` 不需要），本机通过平台补丁跳过，详见 [esp32.md](docs/esp32.md) §2。

## 清理与还原

```powershell
# 只清理 STM32F103 构建产物（不擦芯片）
python mcu.py clean -Target stm32

# 清理 NUCLEO-F030R8 构建产物
python mcu.py clean -Target stm32 -Project examples\stm32f030r8-blink

# 还原 STM32F103 原始 64KB 固件（仅当本地存在备份文件；OpenOCD 直接烧录，自动校验和复位；需要 ST-Link）
python mcu.py flash -Target stm32 -Firmware backups\stm32f103rc-64k-original-20261220-225446.bin

# 想回到 blink：再烧一次示例（ST-Link 路线；或 UART bootloader 路线）
python mcu.py flash -Target stm32
python mcu.py flash -Target stm32 -Env f103-serial -Port COM9
python mcu.py monitor -Target stm32 -Port COM9 -Baud 115200

# NUCLEO-F030R8 的备份恢复用显式探针 OpenOCD 命令，见 backups/README.md §2
# 重新烧回 F030 blink：
python mcu.py flash -Target stm32 -Project examples\stm32f030r8-blink

# ESP32 的构建副本在 C:\mcu\esp32-blink；不需要时可整个删除，不影响 kit 源码
Remove-Item -Recurse -Force C:\mcu\esp32-blink
```

- 沙箱回退产生的 `.pio-state\` 是可删缓存；已删掉不会影响源码或备份。`examples\stm32-blink\.pio\`、`examples\stm32f030r8-blink\.pio\` 是构建输出（已写入 `.gitignore`）；ESP32 的构建输出在 ASCII 副本 `C:\mcu\esp32-blink\.pio\`，`examples\esp32-blink\.pio\` 不存在（kit 路径不允许 ESP-IDF 构建）。
- `examples\esp32-blink\merged-idf.bin`（ESP-IDF，213488 B）与 `merged-arduino.bin`（Arduino，357120 B，含 `boot_app0.bin`）均已放在 `examples\esp32-blink\` 和 `docs/evidence\`；重新构建后可按 [esp32.md](docs/esp32.md) §4.2/§4.3 重新生成。
- **原始固件备份 `backups\*.bin` 只保留在本地，不随公开 GitHub 仓库发布**（`.gitignore` 已排除；哈希记录在 [backups/SHA256SUMS.txt](backups/SHA256SUMS.txt)）。从 GitHub 克隆后这些恢复命令没有本地备份可烧；请先备份自己的板子。
- 不要把 `-Method pyocd` 当作 F103 恢复手段；不要用 chip erase / mass erase / option bytes 排错。详见 [docs/stm32.md](docs/stm32.md) §7、§9 与 [docs/troubleshooting.md](docs/troubleshooting.md) §8。
- F103 用 UART bootloader 验证时，板子当前 BOOT0 为高（下载模式），app 由 `stm32flash -g` 启动；要恢复“上电直接运行”，请切 **BOOT0=0** 并按复位/重新上电（或接 ST-Link 用默认 `flash -Target stm32` 烧录后正常复位）。

## 还没有验证 / 可选项

1. **ESP32 Arduino 的首次安装/平台 quirk**：env 已验证，本机已装框架包；但 PlatformIO 平台 `espressif32@9.0.0` 还声明了约 933MB 的 `toolchain-riscv32-esp`（`esp32dev` 不需要）。本机验证时跳过了它，重装/升级平台后需重新处理，或等该包下载完成；新机器/干净环境首次构建仍可能触发下载。
2. **实物 LED**：三块板子的串口/SWD 都确认了对应 GPIO 在翻转（ESP32 GPIO2、F103 PC13、F030 PA5），但 LED 是否物理接在这些脚/极性需肉眼或原理图确认。串口 `LED ON/LED OFF` 是不依赖 LED 极性的检查。
3. **STM32F103 串口**：Windows 上测试时 CH340 未连接，COM9 不出现，所以未重新抓 F103 串口/monitor；macOS 已用 CH340 `/dev/cu.usbserial-10`（BOOT0=1）验证 `-Env f103-serial` 烧录、串口输出与 monitor（见 [docs/macos.md](docs/macos.md)）。接回 CH340 后按 [stm32.md](docs/stm32.md) §8 复核；若 BOOT0 仍为高，需切回 0 才能正常复位运行。
4. **STM32F103 板子实物**：确认 LED 在 PC13（低电平点亮）；如不是，改 `examples\stm32-blink\src\main.c` 的 `LED_GPIO_PORT` / `LED_PIN` 后重新 build + flash。
5. **F030 的直刷/恢复限制**：`examples\stm32f030r8-blink` 请用默认 `-Method pio`；`-Method openocd`（CLI 直刷按 F103 硬编码）和 `-Method pyocd`（无 F030 目标）不适用。F030 备份恢复用 [backups/README.md](backups/README.md) §2 的显式探针 OpenOCD。
6. **历史 Windows 硬件快照（2026-12-21 跨平台 CLI 测试 `detect`）**：`COM7`（ESP32 CP210x）、`COM8`（F030 ST-Link VCP）、两个 ST-Link（Nucleo + F103）；F103 CH340 当时未连接（接回后通常为 COM9）。ESP32 构建副本 `C:\mcu\esp32-blink` 保留。macOS 最新快照和端口见 [docs/macos.md](docs/macos.md)；实际硬件以当前 `detect` 为准。
7. **原生 Linux 剩余项**：macOS 已验证 STM32F103（ST-Link / USB-TTL）、ESP32（ESP-IDF / Arduino / esptool）和 NUCLEO-F030R8（板载 ST-Link V2-1 / VCP），以及 `install_toolchain.py`（见 [macos-stm32f103-verification.md](docs/evidence/macos-stm32f103-verification.md)、[macos-esp32-verification.md](docs/evidence/macos-esp32-verification.md) 与 [macos-f030-verification.md](docs/evidence/macos-f030-verification.md)）。macOS 上仍未验证 `-Method pyocd` 直刷、整片备份恢复和 USB 2.0 hub 规避方案；原生 Linux 完整流程仍未验证（仅 WSL 的 `help/doctor/detect`）。Linux 串口权限（`dialout`/udev）、macOS `/dev/cu.*` 驱动、可执行位、ST-Link USB configuration 自动修复与 BOOT0 说明见 [cross-platform.md](docs/cross-platform.md)。
8. **公开仓库**：原始固件备份（`backups/*.bin`）被 `.gitignore` 排除；从 GitHub 克隆后没有这些备份文件，也不含 `.pio` 构建产物。

相关：[docs/route.md](docs/route.md) · [docs/cross-platform.md](docs/cross-platform.md) · [docs/macos.md](docs/macos.md) · [docs/stm32f030.md](docs/stm32f030.md) · [docs/stm32.md](docs/stm32.md) · [docs/esp32.md](docs/esp32.md) · [docs/troubleshooting.md](docs/troubleshooting.md)
