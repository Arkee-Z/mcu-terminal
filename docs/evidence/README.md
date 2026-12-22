# 验证证据（2026-12-20 / 2026-12-21 / 2026-12-22）

这里保存本次纯终端路线验证的关键终端输出副本，便于对照 [../stm32f030.md](../stm32f030.md)、[../stm32.md](../stm32.md)、[../esp32.md](../esp32.md) 和 [../troubleshooting.md](../troubleshooting.md)。

> **入口说明**：2026-12-20/21 的早期 Windows 证据由当时入口（旧的 `mcu.cmd` / `mcu.ps1`）采集，原始 `.log` 保留原样作为历史证据；本页说明文字和复现命令已统一写成当前 Python CLI 入口（Windows `python mcu.py`，macOS/Linux `python3 mcu.py`）。macOS 的 2026-12-22 验证也使用 Python CLI（当时经等价的 `./mcu.sh` 薄包装调用）。会话临时目录 `.tmp-work\`（原始日志、探针草稿与 PlatformIO 临时副本）不属于 kit 交付物；本目录保存精选证据副本。原始文件里的中文路径在 `cmd` 重定向日志中可能显示为 GBK 乱码，属显示问题，不影响工具结果。

## STM32F103（真实硬件，独立 ST-Link V2；早期验证）

| 文件 | 内容 |
|---|---|
| `stm32-build-sandbox-shim.log` | DSH 沙箱中 `python mcu.py build -Target stm32` 自动启用 `.pio-state` 回退并 `[SUCCESS]`；Flash 1192/65536 B，RAM 44/20480 B |
| `stm32-flash-platformio.log` | 默认路径 `python mcu.py flash -Target stm32`（PlatformIO → OpenOCD + ST-Link）：`** Verified OK **`、`** Resetting Target **`、`[SUCCESS]` |
| `stm32-flash-openocd-elf.log` | `python mcu.py flash -Target stm32 -Method openocd`（新加的 `transport select swd` + `reset_config none` 参数）：`device id = 0x00006410`、`flash size = 64 KiB`、`Verified OK` |
| `stm32-restore-openocd-cli.log` | `python mcu.py flash -Target stm32 -Firmware backups\stm32f103rc-64k-original-20261220-225446.bin`（`-Firmware` 默认走 OpenOCD）：整片写回并 `Verified OK` |
| `stm32-restore-readback-sha256.txt` | 恢复后 pyOCD 回读 64KB 的 SHA256 与备份完全一致（`MATCH : True`） |
| `stm32-swd-evidence.log` | stm32 队友 7 次 @600ms 的 `GPIOC->ODR` bit13 采样（0x2000/0x0000 交替）、`GPIOC_CRH=0x44244444`、IDCODE、Flash 容量、option bytes 只读检查 |
| `stm32-odr-samples.log` | Lead 收尾复测：重新烧回 blink 后 `status = Running`，6 次 @600ms 采样交替（含 `go`） |

结论：STM32F103 的构建、ST-Link 烧录、SWD 运行证明、原始固件备份和整片恢复均已实机验证。当时芯片上是旧版仅 blink 的 `examples\stm32-blink`（PC13 每 500ms 翻转），内核 Running；原始 Keil 演示固件只在 `backups\` 中（`.bin` 仅本地，不随公开仓库发布）。

### STM32F103 串口 monitor（CH340 COM9 + UART bootloader，2026-12-21）

结论：F103 的 USART1 串口输出、交互式 `monitor` 以及 UART bootloader 烧录均已实机验证。当前 F103 的 app 通过 `-Env f103-serial -Port COM9` 烧录并由 `stm32flash -g` 启动；`BOOT0` 高（下载模式），正常上电运行需切回 0。详见 [../stm32.md](../stm32.md) §8。

| 文件 | 内容 |
|---|---|
| `stm32f103-build-uart.log` | 当前 UART 版本构建：`bluepill_f103c8`，`[SUCCESS] Took 1.22 seconds`；RAM 116/20480 B、Flash 2156/65536 B |
| `stm32f103-serial-flash.log` | `python mcu.py flash -Target stm32 -Env f103-serial -Port COM9`：PlatformIO → `stm32flash`，`Wrote ... 0x08000980 (100.00%) Done.`、`Starting execution at address 0x08000000... done.`，`f103-serial SUCCESS`（2.31 s） |
| `stm32f103-serial.log` | COM9 115200 8N1 串口输出：连续 `LED OFF`/`LED ON`（9 行；monitor 打开较晚，只显示 LED 行）；`monitor -Target stm32 -Port COM9 -Baud 115200` 交互式也验证通过 |
| `stm32f103-detect-com9.txt` | 收尾时 `detect`：COM8（F030 VCP）、COM9（CH340）、两个 ST-Link（Nucleo + F103）；此收尾快照中 COM7（ESP32）未枚举 |

关键修正：F103 示例在 `HAL_Init()` 前设置 `SCB->VTOR = FLASH_BASE`。F103 从系统 bootloader 启动时，`0x00000000`/异常向量表仍在系统存储区；GO 跳到应用后不会自动切回应用 Flash 的向量表。未修正时 `HAL_Init()` 开启 SysTick 后第一次中断就会回到 bootloader（串口没有后续 LED 行，`stm32flash` 仍能响应）。修正后 LED 行连续输出。ST-Link 正常复位启动时该设置同样安全。

## STM32F030R8（NUCLEO-F030R8，板载 ST-Link V2-1 + VCP COM8，2026-12-21）

结论：F030 的构建、烧录、串口输出、交互式 monitor 和备份恢复均已实机验证。详见 [../stm32f030.md](../stm32f030.md)。

| 文件 | 内容 |
|---|---|
| `stm32f030-build.log` | 首次构建日志：安装/下载 `framework-stm32cubef0`，`[SUCCESS] Took 195.43 seconds`（含下载/安装）；RAM 180/8192 B、Flash 3100/65536 B |
| `stm32f030-build-incremental.log` | 增量构建：`[SUCCESS] Took 0.97 seconds`，同上内存占用 |
| `stm32f030-flash.log` | 默认 `python mcu.py flash -Target stm32 -Project examples\stm32f030r8-blink`：自动试到 ST-Link `066C...`，OpenOCD `board/st_nucleo_f0.cfg`，`device id = 0x20006440`、`flash size = 64 KiB`、`** Verified OK **`、`** Resetting Target **`（PlatformIO 计时 5.32 s） |
| `stm32f030-serial.log` | COM8 115200 串口输出：板载 VCP banner `STM32F030R8 blink: LED on PA5, USART2 115200 8N1 (ST-Link VCP)` 与多行 `LED ON`/`LED OFF`（抓取时用 OpenOCD `reset run` 触发启动 banner） |
| `stm32f030-restore.log` | 把原始 64KB 备份用 OpenOCD 显式探针写回：`device id = 0x20006440`、`Verified OK` |
| `stm32f030-restore-readback-sha256.txt` | 恢复后 OpenOCD `dump_image` 回读 64KB，SHA256 与备份完全一致（`MATCH : True`） |

收尾时 F030 已重新烧回 `examples\stm32f030r8-blink` 的 blink（PA5 + COM8 串口），原始测试固件仅在 `backups\`（不随公开仓库发布）。实测还确认：同时连接两个 ST-Link 时，F103 默认烧录路径仍可用。

## ESP32（ESP-IDF 实机验证，2026-12-20 23:17–23:24）

结论：ESP-IDF 构建、`merge-bin`、PlatformIO 上传、esptool 合并镜像直刷、串口输出、交互式 monitor 均在本机 ESP32 上验证通过。完整说明见 [esp32-normal-terminal-verification.md](esp32-normal-terminal-verification.md)。

| 文件 | 内容 |
|---|---|
| `esp32-normal-terminal-verification.md` | 端到端验证记录：硬件、命令、耗时、产物、串口/monitor、验证边界 |
| `esp32-normal-build-summary.txt` | 普通终端（历史 Windows）全新构建摘要：BUILD_EXIT=0、141 s、产物大小与哈希、merge-bin |
| `esp32-normal-flash-monitor-summary.txt` | 后续普通终端运行：detect/doctor=0、增量构建、PlatformIO upload、esptool 直刷、两次串口证据均为 True |
| `esp32-normal-flash-monitor-transcript.log` | 上述烧录/串口会话的终端记录（UTF-8 BOM） |
| `esp32-serial-pio.log`、`esp32-serial-esptool.log` | 两条烧录路径之后的 115200 串口输出：启动 banner、`target=esp32, cores=2`、`LED ON/LED OFF` |
| `esp32-merged-idf.bin` | 实测合并镜像（213488 B，SHA256 `2D51C2AB…43C5E3`）；与 `examples\esp32-blink\merged-idf.bin` 相同 |
| `esp32-chip-identity.log` | esptool 读取的芯片身份：`ESP32-D0WD-V3` rev3.1、MAC `f4:2d:c9:71:3b:68` |
| `esp32-detect-com7.log` | 普通终端 `detect`：COM7（CP210x）+ ST-Link |

未验证项：实物 LED 是否物理接在 GPIO2（串口确认 GPIO2 在翻转，实物需肉眼/原理图确认）。

### ESP32 Arduino env（`esp32dev-arduino`，2026-12-21）

结论：Arduino env 构建、PlatformIO 上传、串口、交互式 monitor、Arduino 合并镜像 + esptool 直刷均已验证。完整记录见 [`esp32-arduino-verification.md`](esp32-arduino-verification.md)。

| 文件 | 内容 |
|---|---|
| `esp32-arduino-verification.md` | 端到端记录：框架版本/安装、构建、PlatformIO 上传、monitor、合并镜像、RISC-V 工具链跳过说明 |
| `esp32-arduino-build.log` | `build -Env esp32dev-arduino`：`[SUCCESS]` 34.11 s；RAM 23208/327680 B（7.1%）、Flash 287613/1310720 B（21.9%） |
| `esp32-arduino-flash.log` | PlatformIO 上传：bootloader@0x1000、partitions@0x8000、`boot_app0.bin`@0xe000、firmware@0x10000；Hash verified；12.46 s |
| `esp32-arduino-serial.log` | COM7 串口输出：ESP32 启动日志、`ESP32 Arduino blink: LED on GPIO2, serial 115200 8N1`、`LED ON`/`LED OFF`（各 5 次） |
| `esp32-arduino-merge.log` | esptool 5.7.0 `merge-bin` 输出：写入 `merged-arduino.bin` |
| `esp32-arduino-esptool-flash.log` | `-Method esptool` 把合并镜像写到 0x0：Hash verified，3.7 s |
| `esp32-arduino-esptool-serial.log` | 直刷后的串口输出：banner + `LED ON`/`LED OFF`（各 4 次） |
| `esp32-arduino-merged.bin` | 357120 B，SHA256 `BDEEDB67…61ECE2`；与 `examples\esp32-blink\merged-arduino.bin` 相同 |
| `espressif32-9.0.0-skip-riscv32-arduino.patch` | 本机跳过 `toolchain-riscv32-esp` 的 `platform.py` 改动样例（ESP32 用 Xtensa，不需要该 933MB 工具链） |

### ESP32 沙箱 / Unicode 调查（背景，不是当前验证结论）

以下文件记录了为什么 ESP32 构建必须用普通终端（历史 Windows）和 ASCII 路径；DSH 沙箱里的限制仍然存在（CLI 会快速拦截）。

| 文件 | 内容 |
|---|---|
| `esp32-project-config.txt` | `python -m platformio project config` 片段：`default_envs = esp32dev`，两个 env 配置解析正常 |
| `esp32-sandbox-guard.log` | 沙箱中 `python mcu.py build -Target esp32` 被 CLI 提前拦截的输出（避免卡在 CMake/Ninja） |
| `esp32-session-evidence.md` | 调查记录：Arduino 框架未安装且网络受限、Ninja→cmd.exe 卡住、Unicode 根因等（历史记录；最终验证结论看上面的新文件） |
| `esp32-trycompile-build.ninja` | 复现用的 CMake/Ninja try_compile 产物（5887 B） |
| `esp32-build-ninja-encoding.txt` | 上面 build.ninja 的编码检查输出（非 UTF-8，含 GBK 字节 `CE C4 B5 B5`） |
| `esp32-check-build-ninja.py` | 编码检查脚本，可复跑：`python docs\evidence\esp32-check-build-ninja.py docs\evidence\esp32-trycompile-build.ninja` |
| `esp32-minimal-cmake-ninja-repro.py` | 最小 CMake+Ninja 工程复现脚本（证明沙箱卡死与工程/中文路径无关） |

## macOS（STM32F103 + ST-Link V2 / USB-TTL，2026-12-22）

结论：macOS（Apple Silicon）上通过 Python CLI（`python3 mcu.py`；当时也用过等价的 `mcu.sh` 薄包装）完成了 STM32F103 的构建、PlatformIO 上传、直接 OpenOCD 烧录和 SWD 运行证明；另用 USB-TTL（CH340 `/dev/cu.usbserial-10`，BOOT0=1）验证了 UART bootloader 串口烧录、串口输出和交互式 monitor；`install_toolchain.py` 完整运行通过。ESP32/F030 当时未连接，未做 macOS 实测。完整记录见 [`macos-stm32f103-verification.md`](macos-stm32f103-verification.md)。

| 文件 | 内容 |
|---|---|
| `macos-stm32f103-verification.md` | macOS 验证记录：环境、版本、执行步骤、端口过滤修复、可执行位问题、验证边界 |
| `macos-doctor.log` | `python3 mcu.py doctor`：macOS 27.2.1 arm64、Python 3.14.6、PlatformIO 6.2.0、OpenOCD、ST-Link；`Result: core tools are ready.` |
| `macos-detect.log` | 修复后 `detect`：只有 ST-Link 探针，`/dev/cu.debug-console` 等虚拟/蓝牙端口被归入 skipped |
| `macos-install-toolchain.log` | `python3 install_toolchain.py`：5 个 env 均 `Already up-to-date`，doctor 通过 |
| `macos-build-f103.log` | F103 增量构建：`[SUCCESS] Took 0.34 seconds`；RAM 116/20480 B、Flash 2156/65536 B |
| `macos-flash-f103-platformio.log` | `python3 mcu.py flash -Target stm32`：PlatformIO → ST-Link/OpenOCD，`** Verified OK **`、`** Resetting Target **`，复测 1.11 s |
| `macos-flash-f103-openocd.log` | `-Method openocd -Firmware ...` 直刷：`STLINK V2J37S7`、`device id = 0x00006410`、`flash size = 64 KiB`、`Verified OK` |
| `macos-swd-samples.log` | pyOCD 7 次 `read32 0x4001100C`：`0x00000000` / `0x00002000` 交替，内核 Running |
| `macos-flash-f103-uart.log` | USB-TTL `/dev/cu.usbserial-10` + `-Env f103-serial`（BOOT0=1）：stm32flash `Device ID: 0x0410`、`Wrote address 0x08000980 (100.00%) Done.`、`Starting execution`、`SUCCESS`（捕获复测 1.40 s） |
| `macos-f103-uart-serial.log` | USB-TTL 115200 8N1 串口输出：连续 `LED ON`/`LED OFF`（各 3 次）；`monitor -Target stm32 -Port /dev/cu.usbserial-10` 交互式验证通过 |
| `macos-detect-usbttl.log` | USB-TTL 阶段 `detect`：识别 `/dev/cu.usbserial-10`（CH340），无 ST-Link 探针；虚拟/蓝牙端口被跳过 |

macOS 上修复的问题：`detect` 原先会把 `hwid == n/a` 的 `/dev/cu.debug-console`、Bluetooth 端口和蓝牙音频设备列为 USB 串口；现在 `mcu.py` 会过滤为 skipped；USB-TTL 仍正常显示。另：当前工作区文件是从别处同步的拷贝，初始缺少可执行位，`chmod +x mcu.sh install-toolchain.sh ...` 后正常；Git 仓库中的脚本模式为 `100755`。USB-TTL 阶段发现本机 DTR 脉冲可复位进系统 bootloader（BOOT0=1），便于再次串口烧录；不同转接板接线不同。

## macOS（ESP32，2026-12-22）

结论：macOS（Apple Silicon）上通过 Python CLI（`python3 mcu.py`；当时也用过等价的 `mcu.sh` 薄包装）完成了 ESP32 的 ESP-IDF 构建/上传/串口/monitor、Arduino env 构建/上传/串口/monitor，以及 `merged-idf.bin` / `merged-arduino.bin` 的 esptool 直刷。完整记录见 [`macos-esp32-verification.md`](macos-esp32-verification.md)。

| 文件 | 内容 |
|---|---|
| `macos-esp32-verification.md` | macOS ESP32 验证记录：环境、构建/上传/串口/monitor、esptool 直刷、验证边界 |
| `macos-detect-esp32.log` | `python3 mcu.py detect`：识别 CP2102 `/dev/cu.usbserial-0001`；虚拟/蓝牙端口被跳过 |
| `macos-esp32-build-idf.log` | ESP-IDF 首次构建：`[SUCCESS] Took 169.80 seconds`；RAM 13692/327680 B、Flash 147405/1048576 B |
| `macos-esp32-flash-platformio.log` | ESP-IDF PlatformIO 上传：`Hash of data verified`、`Hard resetting via RTS pin...`，57.14 s |
| `macos-esp32-serial-idf.log` | ESP-IDF 串口：ESP-IDF 6.1.1、chip rev v3.1、4MB、banner + `LED ON`/`LED OFF`（含原始 ROM 噪声） |
| `macos-esp32-build-arduino.log` | Arduino env 构建：`[SUCCESS] Took 5.18 seconds`；RAM 23208/327680 B、Flash 287581/1310720 B |
| `macos-esp32-flash-arduino.log` | Arduino env PlatformIO 上传：`Hash of data verified`，6.10 s |
| `macos-esp32-serial-arduino.log` | Arduino 串口：`ESP32 Arduino blink: LED on GPIO2...` + `LED ON`/`LED OFF` |
| `macos-esp32-esptool-merged-idf.log` | `merged-idf.bin`（213488 B）esptool 直刷 0x0：`Hash of data verified` |
| `macos-esp32-esptool-merged-arduino.log` | `merged-arduino.bin`（357120 B）esptool 直刷 0x0：`Hash of data verified` |

ESP-IDF 与 Arduino 两个 env 的交互式 monitor 均在 macOS 上验证；最后烧录的是 `merged-arduino.bin`，之后串口/monitor 正常。

## macOS（NUCLEO-F030R8，2026-12-22）

结论：macOS（Apple Silicon）上通过 Python CLI（`python3 mcu.py`；当时也用过等价的 `mcu.sh` 薄包装）完成了 NUCLEO-F030R8 的构建、跨平台 Python/OpenOCD helper 烧录（自动选中板载 ST-Link V2-1，`Verified OK`）、VCP 串口与交互式 monitor。验证中发现并修复了 macOS 上 ST-Link V2-1 的 USB configuration 未设置问题（见 [`macos-f030-verification.md`](macos-f030-verification.md)）。

| 文件 | 内容 |
|---|---|
| `macos-f030-verification.md` | macOS F030 验证记录：环境、USB configuration 问题与自动修复、构建/烧录/串口/monitor、验证边界 |
| `macos-stlink-auto-repair.log` | 人为清除 ST-Link USB configuration 后运行 `python3 mcu.py detect`：打印 NOTE 并恢复 `/dev/cu.usbmodem103` + NUCLEO-F030R8 探针 |
| `macos-f030-detect.log` | 正常 `detect`：VCP `/dev/cu.usbmodem103`、NUCLEO-F030R8 探针 |
| `macos-f030-build.log` | F030 构建：`[SUCCESS] Took 1.84 seconds`；RAM 180/8192 B、Flash 3100/65536 B |
| `macos-f030-flash.log` | `python3 mcu.py flash -Target stm32 -Project examples/stm32f030r8-blink`：自动选中 ST-Link `066C...`，OpenOCD `board/st_nucleo_f0.cfg`，`Verified OK`、`Resetting Target` |
| `macos-f030-flash-autorepair.log` | 人为清除 ST-Link USB configuration 后执行 `python3 mcu.py flash -Target stm32 -Project examples/stm32f030r8-blink`：打印 NOTE，自动恢复 configuration 并完成 `Verified OK` 烧录 |
| `macos-f030-serial.log` | VCP 115200 串口输出：`LED ON`/`LED OFF`（各 3 次） |
| `macos-f030-serial-banner.log` | OpenOCD `reset run` 触发启动后的 banner：`STM32F030R8 blink: LED on PA5...` + 连续 LED 行 |

macOS 上 ST-Link V2-1 的自动修复已加入 `tools/mcu_lib.py`：`ensure_macos_stlink_usb_configuration()`（仅 macOS、仅未配置的 ST-Link），并在 `mcu.py` 的 detect/flash/monitor 与 F030 helper 中调用。已知社区报告 macOS Tahoe + Apple Silicon 的 USB-C 与 ST-Link V2-1 枚举不稳定，USB 2.0 hub + USB-C→USB-A 转接是可尝试的规避方式（本机未验证 hub 方案）。

## 复现方式

```powershell
# STM32F103（沙箱内外都可；沙箱内会自动启用 .pio-state 回退）
python mcu.py doctor
python mcu.py build -Target stm32
# ST-Link 路线（BOOT0=0；本机 F103 ST-Link 已重新识别）
python mcu.py flash -Target stm32
# UART bootloader 路线（BOOT0 高、CH340 在 PA9/PA10；本次验证使用）
python mcu.py flash   -Target stm32 -Env f103-serial -Port COM9
python mcu.py monitor -Target stm32 -Port COM9 -Baud 115200
# 恢复原始固件（仅当本地有备份 .bin 且 ST-Link 已连接时；恢复完再 flash 一次可回到 blink）
python mcu.py flash -Target stm32 -Firmware backups\stm32f103rc-64k-original-20261220-225446.bin

# NUCLEO-F030R8（板载 ST-Link + VCP COM8；自动选探针）
python mcu.py build   -Target stm32 -Project examples\stm32f030r8-blink
python mcu.py flash   -Target stm32 -Project examples\stm32f030r8-blink
python mcu.py monitor -Target stm32 -Port COM8 -Project examples\stm32f030r8-blink -Baud 115200
# 备份 .bin 在本地时：按 backups/README.md §2 的 OpenOCD 显式探针命令写回

# ESP32 ESP-IDF：必须在普通终端（不要在 DSH 沙箱内），并用纯 ASCII 工程路径
Copy-Item -Recurse examples\esp32-blink C:\mcu\esp32-blink
python mcu.py build   -Target esp32 -Project C:\mcu\esp32-blink
python mcu.py flash   -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink
python mcu.py monitor -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink -Baud 115200
# 或者直接烧合并镜像（不需要重新构建）
python mcu.py flash   -Target esp32 -Port COM7 -Method esptool -Firmware examples\esp32-blink\merged-idf.bin -Address 0x0

# ESP32 Arduino env（2026-12-21 已验证；Arduino 用 SCons，不需要普通终端里的 CMake）
python mcu.py build   -Target esp32 -Env esp32dev-arduino -Project C:\mcu\esp32-blink
python mcu.py flash   -Target esp32 -Port COM7 -Env esp32dev-arduino -Project C:\mcu\esp32-blink
python mcu.py monitor -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink -Env esp32dev-arduino -Baud 115200
# Arduino 合并镜像（含 boot_app0.bin）直刷
python mcu.py flash   -Target esp32 -Port COM7 -Method esptool -Firmware examples\esp32-blink\merged-arduino.bin -Address 0x0
```

> 原始固件 `backups\*.bin` 只在本机保留，不提交到公开 GitHub 仓库；从仓库克隆后先备份自己的板子再烧录。
