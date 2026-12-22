# 纯终端路线：ESP32 + STM32（Python CLI；Windows / macOS / Linux）

不装 IDE。改代码、构建、烧录、看串口都在终端里完成，统一入口是 Python CLI：Windows `python mcu.py`，Linux/macOS `python3 mcu.py`。旧的 `mcu.cmd` / `mcu.ps1` 保留兼容，不再作为文档入口。

本文件只回答"按什么顺序学、每阶段做什么、怎么算学会"；板子引脚、框架 API 和实测细节见 [stm32f030.md](stm32f030.md)、[stm32.md](stm32.md)、[esp32.md](esp32.md)；报错先查 [troubleshooting.md](troubleshooting.md)。跨平台 CLI（Windows/Linux/macOS）见 [cross-platform.md](cross-platform.md)；**macOS 实测汇总**（三块板子、ST-Link V2-1 自动修复、限制）见 [macos.md](macos.md)，逐条记录见 [evidence/macos-stm32f103-verification.md](evidence/macos-stm32f103-verification.md)、[evidence/macos-esp32-verification.md](evidence/macos-esp32-verification.md)、[evidence/macos-f030-verification.md](evidence/macos-f030-verification.md)。

## 先确认手上的硬件

| 板子 | 现状 | 烧录通道 | 串口 | 备注 |
|---|---|---|---|---|
| STM32F103（64KB 中容量板；board 定义 `bluepill_f103c8`，实物以丝印和芯片读数 0x1FFFF7E0 为准） | 已接独立 ST-Link V2 和 CH340 USB-UART（COM9）；当前用 UART bootloader 烧录/启动，BOOT0 高 | ST-Link / SWD：`flash -Target stm32`（BOOT0=0，无需 `-Port`）；UART bootloader：`flash -Target stm32 -Env f103-serial -Port COM9`（BOOT0=1，本轮验证） | CH340 USB-UART **COM9**（USART1 PA9/PA10，115200 8N1）；ST-Link V2 无 VCP | 示例工程 `examples\stm32-blink`（PC13 低电平点亮 + USART1 输出；板型未最终确认，以 [stm32.md](stm32.md) 为准）；串口 monitor 已验证；ST-Link 路径需 BOOT0=0 才能复位后自运行 |
| STM32F030R8（NUCLEO-F030R8，Cortex-M0，64KB Flash / 8KB RAM） | 已接板载 ST-Link V2-1，可实机烧录；VCP = COM8 | ST-Link / SWD：`flash -Target stm32 -Project examples\stm32f030r8-blink`（自动选探针，无需 `-Port`） | 板载 ST-Link VCP（本机 COM8，USART2 PA2/PA3，115200 8N1） | 示例工程 `examples\stm32f030r8-blink`；LED = PA5（高电平亮）；构建/烧录/串口/monitor 均已实机验证（见 [stm32f030.md](stm32f030.md)）；多 ST-Link 时用自定义 upload 自动选 Nucleo 探针 |
| ESP32（ESP32-D0WD-V3，4MB Flash） | 已接 USB-UART（**COM7**，CP210x `10C4:EA60`），可实机烧录 | USB-UART：`flash -Target esp32 -Port COM7` | 同一个 USB-UART 口（COM7） | 示例工程 `examples\esp32-blink` 含 `esp32dev`（ESP-IDF，默认）与 `esp32dev-arduino`（Arduino）两个 env；**两个 env 的构建/PlatformIO 上传/串口/monitor/合并镜像直刷均已实机验证**（ESP-IDF 在普通终端 + ASCII 副本；Arduino 用 SCons，2026-12-21 在当前终端验证）。Arduino 框架已安装；平台还声明了非必需的 933MB riscv32 工具链，本机验证时跳过。见 [esp32.md](esp32.md)、[evidence/esp32-normal-terminal-verification.md](evidence/esp32-normal-terminal-verification.md)、[evidence/esp32-arduino-verification.md](evidence/esp32-arduino-verification.md) |

2026-12-21 **跨平台 CLI 测试**时 `detect` 显示 **COM7**（ESP32 CP210x）、**COM8**（F030 ST-Link VCP）、两个 ST-Link（Nucleo `NUCLEO-F030R8` + F103 独立 ST-Link），以及蓝牙 COM3–COM6（跳过）；F103 CH340 当时未连接（此前 F103 串口验证时曾是 **COM9**）。换机器/插拔后以 `detect` 为准；ESP32 CPU 是 ESP32-D0WD-V3 rev3.1，MAC `f4:2d:c9:71:3b:68`；F030 探针唯一 ID `066CFF343339415043225136`。

> 上表和这段是 **Windows 2026-12-21 快照**；macOS 上的端口名不同（`/dev/cu.usbmodem*`、`/dev/cu.usbserial-*`），最新验证流程与端口见 [macos.md](macos.md)。

## 先记住这些命令

在 kit 根目录运行：

```powershell
python mcu.py detect                         # serial ports + debug probes
python mcu.py doctor                         # Python / PlatformIO / esptool / pyOCD / OpenOCD / examples
python mcu.py build  -Target stm32           # build examples\stm32-blink (F103，含 USART1)
python mcu.py flash  -Target stm32           # F103 via ST-Link (BOOT0=0; no -Port needed)
# F103 UART bootloader（BOOT0=1、CH340 COM9；本轮串口验证路径）
python mcu.py flash   -Target stm32 -Env f103-serial -Port COM9
python mcu.py monitor -Target stm32 -Port COM9 -Baud 115200
# NUCLEO-F030R8（板载 ST-Link + VCP COM8；自动选 Nucleo 探针）
python mcu.py build   -Target stm32 -Project examples\stm32f030r8-blink
python mcu.py flash   -Target stm32 -Project examples\stm32f030r8-blink
python mcu.py monitor -Target stm32 -Port COM8 -Project examples\stm32f030r8-blink -Baud 115200
# ESP32（ESP-IDF）需在普通终端中、用 ASCII 工程副本：
Copy-Item -Recurse examples\esp32-blink C:\mcu\esp32-blink
python mcu.py build   -Target esp32 -Project C:\mcu\esp32-blink
python mcu.py flash   -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink
python mcu.py monitor -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink -Baud 115200
# ESP32 Arduino env（已装框架并验证；SCons，不需要 CMake/普通终端）
python mcu.py build   -Target esp32 -Env esp32dev-arduino -Project C:\mcu\esp32-blink
python mcu.py flash   -Target esp32 -Port COM7 -Env esp32dev-arduino -Project C:\mcu\esp32-blink
python mcu.py monitor -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink -Env esp32dev-arduino -Baud 115200
# F103 也可以直接看 CH340 串口（不需要 monitor 也可用 pyserial 读 COM9）
python mcu.py clean  -Target stm32           # remove build output only; does not erase the chip
```

- **NUCLEO-F030R8 的要点**：板载 ST-Link 是第二个探针，OpenOCD 默认会选到 F103 那个；示例的 `platformio.ini` 用 `upload_command` 调 `tools\flash-stm32f030.ps1` 自动选择 STM32F030 探针（可用环境变量 `MCU_STLINK_SERIAL=<serial>` 覆盖）。F030 烧录走 SWD，不需要 `-Port`；`monitor` 用板载 VCP COM8。F030 只用默认 `-Method pio`（`-Method openocd`/`pyocd` 未适配）。详见 [stm32f030.md](stm32f030.md)。
- **ESP32 的重要前提**：1) 在普通终端（不在 DSH 沙箱）里运行；2) 本 kit 路径含中文，ESP-IDF 必须用纯 ASCII 工程副本（`Copy-Item` 到 `C:\mcu\esp32-blink`），build/flash/monitor 都加 `-Project C:\mcu\esp32-blink`。`mcu.py` 会对非 ASCII 的 ESP-IDF 路径快速报错并打印这条复制命令。3) `monitor` 需要交互式终端；管道/重定向 stdin 会被 PlatformIO 拒绝。ESP32 的实测构建/烧录/串口/monitor 记录见 [evidence/esp32-normal-terminal-verification.md](evidence/esp32-normal-terminal-verification.md)。
- 命令统一写成 `python mcu.py ...`（Linux/macOS 为 `python3 mcu.py ...`）。`mcu.cmd` / `mcu.ps1` 仍存在，但只是为了兼容旧调用，文档不再使用它们；参数与 Python CLI 相同。
- 在受限沙箱（例如 DSH 的 workspace-write 会话）里，`~/.platformio` 不可写时 `mcu.py` 会自动启用 `tools\pio_sandbox`：可写缓存放到 kit 本地 `.pio-state\`，复用已装的 core/venv/平台/包，并打印一条 `NOTE: PlatformIO core directory ... is not writable here (sandbox)`；这是预期回退，不是错误。普通终端不会触发。ESP-IDF 构建在沙箱里会被 CLI 提前拦截（见阶段 1 的 ESP32 说明）。
- `detect`、`doctor` 不带参数；`build`、`flash`、`monitor`、`clean` 必须带 `-Target esp32|stm32`。
- 常用可选项：`-Project <dir>` 换成自己的工程；`-Env <env>` 指定 PlatformIO env（不指定时用 `platformio.ini` 的默认 env；例如 ESP32 用 `-Env esp32dev-arduino` 切到 Arduino 环境）；`-Baud <n>` 只影响 monitor（默认 115200）；`-Firmware <file>`、`-Address <hex>`、`-Mcu <target>` 属于直刷/预编译镜像路线，正常学习用默认值即可。
- `-Method`：ESP32 支持 `pio|esptool`，STM32 支持 `pio|openocd|pyocd`。默认：编译出来的工程用 `pio`；STM32 给 `-Firmware` 时默认 `openocd`；ESP32 给 `-Firmware` 时默认 `esptool`。
- `-AllowSandbox`（可选）：只用于在 DSH 沙箱里强行尝试 ESP-IDF 构建；默认 `mcu.py` 会在沙箱里直接拦截并报错，避免卡在 `Reading CMake configuration...`。它不是让 ESP-IDF 在沙箱里可用的修复，见 troubleshooting §11。
- 默认工程：`examples\stm32-blink`（F103，默认 env `bluepill_f103c8`，STM32Cube HAL + USART1；另提供 `f103-serial` env 走 UART bootloader）；`examples\stm32f030r8-blink`（NUCLEO-F030R8，env `nucleo_f030r8`，STM32Cube HAL + USART2 VCP）；`examples\esp32-blink`（`esp32dev` ESP-IDF 和 `esp32dev-arduino` Arduino 两个 env，默认 env 见 `platformio.ini`，用 `-Env` 指定）。
- STM32F103 的烧录/整片还原走默认 `flash -Target stm32`（PlatformIO + OpenOCD + ST-Link）或 `-Method openocd`（PlatformIO 自带的 OpenOCD，直接烧 `.elf/.bin/.hex`，支持整片还原）。`-Method pyocd` 只适合读寄存器/取证据或小镜像备用：它对这块 64KB 中容量板的擦写不完全可靠，不要用它做整片还原或 chip/mass erase。STM32F030R8 用 `-Project examples\stm32f030r8-blink` 的默认 `flash`（自定义 upload 自动选探针），它的 `-Method openocd`/`pyocd` 未适配。例如还原 F103 原始 64KB 备份（备份 `.bin` 仅本地保留，不随公开仓库发布）：

```powershell
python mcu.py flash -Target stm32 -Firmware backups\stm32f103rc-64k-original-20261220-225446.bin
```

（`-Firmware` 对 STM32 默认用 openocd；`.bin` 默认写到 `0x08000000`。）详见 [troubleshooting.md](troubleshooting.md) §3、§8。

## 阶段总览

| 阶段 | 主题 | 新增的关键概念 | 备注 |
|---|---|---|---|
| 0 | 环境与第一性原理 | 工具链、下载口、启动模式、电气安全 | 先做 |
| 1 | Blink | 改代码 → build → flash → 观察 | STM32F103、STM32F030R8、ESP32 均已实机验证（ESP32 用 ASCII 副本；F030 自动选探针） |
| 2 | UART | printf、波特率、monitor | ESP32（COM7）、F030（COM8，板载 VCP）、F103（COM9，CH340）均已实测 |
| 3 | GPIO 输入 | 上拉/下拉、消抖、事件 | 三块板（F030 资源最少，注意引脚复用） |
| 4 | 定时器 / PWM | 硬件时基、非阻塞、占空比 | 三块板 |
| 5 | ADC | 模拟量、分辨率、量程 | 三块板 |
| 6 | I2C / SPI | 同步总线、扫描、读寄存器 | 三块板 |
| 7 | 中断 | ISR、`volatile`、延后处理 | 三块板 |
| 8 | RTOS | 任务、队列、优先级、阻塞 | ESP32 必做；F103 选做；F030 只有 8KB RAM，先掌握状态机/定时器 |
| 9 | 工程化 | 自己的工程、调试、git、深入方向 | 收尾 |

---

## 阶段 0 环境与第一性原理

**目标**：能逐环确认"写代码 → 编译 → 下载 → 运行 → 观察"这条链路；分清下载口、调试口和串口。

**练习**
1. 在 kit 根目录执行 `detect` 和 `doctor`，确认当前连接的板子与工具链正常：2026-12-21 跨平台 CLI 测试时 `detect` 显示 `COM7`（ESP32）、`COM8`（F030 VCP）、两个 ST-Link（Nucleo + F103）；F103 CH340 当时未连接（此前为 `COM9`）。接回相应板子后按 `detect` 显示的端口/探针使用。新环境可先运行工具链安装器（`python install_toolchain.py` 或 `python3 install_toolchain.py`，详见 [cross-platform.md](cross-platform.md)）；若 `detect` 看不到 USB-UART，先按 [troubleshooting.md](troubleshooting.md) §1 装 CP2102/CH340 驱动。`doctor` 若报缺工具，在普通终端装：`python -m pip install -U platformio` / `python -m pip install -U esptool` / `python -m pip install pyocd` / `python -m pip install pyserial`（本机已齐，无需重装）。
2. 打开 `examples\stm32-blink\platformio.ini`、`examples\stm32f030r8-blink\platformio.ini` 和 `examples\esp32-blink\platformio.ini`，确认板型、框架、下载方式；浏览 `src` 里的入口函数。F103 的 `platformio.ini` 现在有默认 `bluepill_f103c8`（ST-Link）和 `f103-serial`（UART bootloader）两个 env。
3. 认清物理接口：STM32F103 除了独立 ST-Link 的 SWDIO / SWCLK / GND，还接了 CH340 的 TX/RX 到 PA9/PA10（COM9）；本轮 F103 用 UART bootloader 烧录/启动，**当前 BOOT0 为高**（系统 bootloader）。要正常上电运行，F103/F030 的 BOOT0 跳线都应保持 0（从主 flash 启动）；ESP32 正常启动时 GPIO0 为高，下载时要拉低。NUCLEO-F030R8 的板载 ST-Link 已把 SWD 和 VCP 串口接好，只需一根 USB 线；ESP32 也用 USB 线。
4. 守住安全线：不要做 mass erase / chip erase、不要写 option bytes 或读出保护（RDP）；覆盖前先备份。本机已把 F103 和 F030 的原始 64KB flash 备份在 `backups\`（`*.bin` 仅本地保留，不随公开仓库发布；哈希见 [backups/README.md](../backups/README.md)）。F103 还原用 `flash -Target stm32 -Firmware backups\stm32f103rc-64k-original-20261220-225446.bin`（走 OpenOCD，需要 ST-Link，全镜像安全；UART bootloader 不用于整片恢复）；F030 还原用 [backups/README.md](../backups/README.md) §2 的显式探针 OpenOCD。`clean` 只删 `.pio` 构建产物，不等于擦芯片。

**关键命令**

```powershell
# 新环境（Windows/Linux/macOS 的跨平台安装器；--dry-run 可先看计划）
python install_toolchain.py
python mcu.py detect
python mcu.py doctor
python -m platformio --version
```

**完成标准**：`doctor` 输出 `Result: core tools are ready.`；你能说出 STM32F103（独立 ST-Link/SWD，或 UART bootloader + CH340 COM9）、NUCLEO-F030R8（板载 ST-Link/SWD + 板载 VCP COM8）和 ESP32（USB-UART **COM7**）各走哪条下载通道、串口用哪个口、各自的 LED 在哪个引脚；知道 F103 上次 UART 验证时 BOOT0 为高、正常上电运行需切回 0；知道 ESP32 的 ESP-IDF 构建需要普通终端 + ASCII 工程路径，而 Arduino env 用 SCons（已装框架并在当前终端验证），F030 烧录要自动选择 Nucleo 的探针。

**第一性原理（后面每阶段都会用到）**

- 芯片 = CPU + flash（掉电不丢的程序）+ RAM（运行中的变量）+ 外设（GPIO / UART / 定时器 / ADC / I2C / SPI ...）。
- `build` 只在本机生成 `.pio\build\<env>\firmware.*`；`flash` 才写芯片；`monitor` 只读串口。改了代码必须重新 build + flash。
- 串口（UART）是你的 printf，不是调试器；STM32 的下载/调试走 SWD（ST-Link），ESP32 的下载走 UART（所以需要 BOOT 模式）。
- 3.3V 逻辑，所有设备必须共地（GND）。不要把 5V 信号直接接 GPIO；USB-UART 转接板选 3.3V TTL 电平。
- 中断和 RTOS 只是改变"谁来等、怎么等"，不改变硬件时序和电气事实。

---

## 阶段 1 Blink

**目标**：跑通最小闭环，确认板载 LED 的引脚和有效电平。

**练习**
- STM32F103：把 `examples\stm32-blink\src\main.c` 里的 `HAL_Delay(500)` 改成 `100` 或 `1000`，重新 build + flash，观察 PC13 LED 的节奏变化（低电平点亮）；同时可以看 COM9 的 `LED ON/OFF` 节奏（示例已加 USART1，见阶段 2）。当前 BOOT0 高时用 `flash -Target stm32 -Env f103-serial -Port COM9`；切回 BOOT0=0 并接 ST-Link 时用默认 `flash -Target stm32`。PC13 是按常见接法选的，实物 LED 若不在 PC13，用 SWD 的 `GPIOC->ODR` 读数验证（见 [stm32.md](stm32.md) §6）。
- STM32F030R8（NUCLEO-F030R8）：把 `examples\stm32f030r8-blink\src\main.c` 的 `HAL_Delay(500)` 改成 `100` 或 `1000`，重新 build + flash；LED 是 PA5（LD2，高电平亮），同时 USART2 会在 COM8 打印 `LED ON/LED OFF`，即使不看 LED 也能从串口判断节奏。两个 ST-Link 同时连接时，F030 示例的 `upload_command` 会自动选到 Nucleo 探针（见 [stm32f030.md](stm32f030.md)）。
- ESP32：两个 env 均已实机验证（COM7 / ESP32-D0WD-V3，GPIO2 + 串口 115200）。ESP-IDF 默认 env `esp32dev` 需在**普通终端**构建；先把示例复制到纯 ASCII 路径（本 kit 路径含中文，ESP-IDF 直接用会触发 `UnicodeDecodeError`），再加 `-Project C:\mcu\esp32-blink` 构建/烧录/monitor。`mcu.py` 对非 ASCII 的 ESP-IDF 路径会快速报错并打印复制命令；DSH 沙箱里仍会拦截 ESP-IDF 构建（`-AllowSandbox` 只能强行尝试，仍会卡住）。Arduino env `esp32dev-arduino` 用 SCons，框架已装，**2026-12-21 已在当前终端构建（34.11 s）/PlatformIO 上传（12.46 s）/串口/交互式 monitor/合并镜像直刷全部验证**；平台额外声明约 933MB 的 riscv32 工具链（esp32 不需要），本机验证时跳过。示例每 500ms 打印 `LED ON` / `LED OFF`。记录见 [evidence/esp32-normal-terminal-verification.md](evidence/esp32-normal-terminal-verification.md) 与 [evidence/esp32-arduino-verification.md](evidence/esp32-arduino-verification.md)。

**关键命令**

```powershell
# STM32F103（kit 根目录）
python mcu.py build -Target stm32
# ST-Link 路线（BOOT0=0）
python mcu.py flash -Target stm32
# UART bootloader 路线（当前 F103：BOOT0=1、CH340 COM9）
python mcu.py flash   -Target stm32 -Env f103-serial -Port COM9
python mcu.py monitor -Target stm32 -Port COM9 -Baud 115200

# STM32F030R8 / NUCLEO-F030R8（自动选 Nucleo 探针；板载 VCP = COM8）
python mcu.py build   -Target stm32 -Project examples\stm32f030r8-blink
python mcu.py flash   -Target stm32 -Project examples\stm32f030r8-blink
python mcu.py monitor -Target stm32 -Port COM8 -Project examples\stm32f030r8-blink -Baud 115200

# ESP32（ESP-IDF；第一次需要复制到 ASCII 路径）
Copy-Item -Recurse examples\esp32-blink C:\mcu\esp32-blink
python mcu.py build   -Target esp32 -Project C:\mcu\esp32-blink
python mcu.py flash   -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink
python mcu.py monitor -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink -Baud 115200
```

**完成标准**：STM32F103 的 PC13 LED 按新间隔闪烁（或 SWD 读到 ODR 在翻转），COM9 上能看到对应节奏的 `LED ON/OFF`（本机已验证）；STM32F030R8 的 PA5 LED 按新间隔闪烁，且 COM8 串口出现 `LED ON/OFF`（本机已验证，实物 LED 以板子为准）；ESP32 用上述 ASCII 副本构建成功、烧录后串口出现启动 banner 与 `LED ON/LED OFF`（此前已验证；实物 LED 以板子为准）；没有烧录报错。若烧录成功但 LED 不亮，先核对引脚和有效电平，再看 troubleshooting 的"烧录/校验失败"。

---

## 阶段 2 UART：printf 与 monitor

**目标**：把程序内部状态通过串口打出来；稳定开关 monitor；理解波特率必须两端一致。

**练习**
- ESP32 示例代码已经在 115200 打印 `LED ON` / `LED OFF`，**已接板实测**：`monitor` 打开即复位，能看到完整 ESP-IDF 启动日志和 LED ON/OFF；接着把打印改成启动 banner + 每秒计数。
- STM32F030R8 示例已经用 **USART2（PA2 TX / PA3 RX）** 输出，板载 ST-Link VCP 就是 COM8；**已实测** `monitor -Target stm32 -Port COM8 -Project examples\stm32f030r8-blink` 能看到 `STM32F030R8 blink...` 和 LED ON/OFF。接着把打印改成启动 banner + 每秒计数，或加按键计数。
- STM32F103 示例已经初始化 **USART1（PA9 TX / PA10 RX，115200 8N1）** 并打印启动 banner + `LED ON/LED OFF`，**已实测**：`monitor -Target stm32 -Port COM9 -Baud 115200` 连续输出 LED 行。示例用 `HAL_UART_Transmit` 发字符串，没有做 `printf` 重定向（需要的话自己接 `_write` 或改用 `HAL_UART_Transmit`）。当前 F103 用 UART bootloader/BOOT0 高，app 由 `stm32flash -g` 启动；banner 只在 app 启动瞬间打印，打开 monitor 较晚会只看到 LED 行。
- 串口硬件：STM32F103 必须外接 3.3V USB-UART（转接板 RX ← STM32 PA9(TX)，转接板 TX → STM32 PA10(RX)，GND ↔ GND；不要用 RS-232 电平）；本机用 CH340，端口 **COM9**。**NUCLEO-F030R8 的板载 VCP 是 COM8**；ESP32 的 CP210x 是 **COM7**（2026-12-21 Arduino 验证收尾时已接）。
- 打开 monitor 后按一下板子的复位键（STM32 的 NRST/复位；ESP32 的 EN/RST），看完整启动输出；F030 也可以用 OpenOCD 的 `reset run` 或板载复位键。**F103 当前 BOOT0 高时按复位会回 UART bootloader**，不会运行 app；UART bootloader 下打开 monitor 通常只能看到 LED 行（banner 在 `stm32flash -g` 启动 app 时已打印）。要看完整启动输出，请把 BOOT0 切到 0，用 ST-Link 烧录，并在 app 启动前打开 monitor（或先打开 monitor 再按复位）。

**关键命令**

```powershell
# F030（板载 VCP = COM8）
python mcu.py monitor -Target stm32 -Port COM8 -Project examples\stm32f030r8-blink -Baud 115200
# F103（外部 CH340，本机 COM9）
python mcu.py monitor -Target stm32 -Port COM9 -Baud 115200
# ESP32
python mcu.py monitor -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink -Baud 115200
```

`-Port` 换成 `detect` 里看到的 USB-UART 口（本机：ESP32 是 COM7、F030 是 COM8、F103 是 COM9）；F103 不接外置串口时，monitor 会提示需要 `-Port`。monitor 需要**交互式终端**，后台/管道 stdin 会被 PlatformIO 拒绝；按 `Ctrl+C` 退出。后续阶段 STM32 的命令默认用 `examples\stm32-blink`（F103）；换 F030 就加 `-Project examples\stm32f030r8-blink` 并把 monitor 的端口换成 COM8；ESP32 同样加 `-Project C:\mcu\esp32-blink`（ESP-IDF 用普通终端；Arduino env 加 `-Env esp32dev-arduino` 即可在当前终端运行），不再重复提醒。ESP32 Arduino 的串口输出实测为 banner + `LED ON/OFF`。

**完成标准**：每次复位都能看到 `boot` 和每秒一行的计数，无乱码；`Ctrl+C` 退出后端口立即释放，紧接着重新 flash 不报占用。F103 当前 BOOT0 高，用 UART bootloader 的 `flash`/`stm32flash -g` 启动；要“复位即运行”，先把 BOOT0 切回 0（并接 ST-Link 烧录）。

---

## 阶段 3 GPIO 输入：按键与消抖

**目标**：读懂输入电平、上拉/下拉和软件消抖，用"事件"而不是"电平"驱动逻辑。

**练习**
- 按键一端接 GPIO、另一端接 GND，GPIO 配内部上拉（按下读到 0）。每按一次翻转 LED，并在串口打印次数。
- 主循环里做 20ms 消抖：检测到变化后等待 20ms 再确认；按住不放只计一次。
- 选脚：ESP32 用普通 GPIO（如 GPIO4、GPIO18），避开启动相关脚 GPIO0/2/5/12/15；STM32F103 用空闲普通 GPIO（如 PB12/PB13/PB14），避开 PC13 LED、PA9/PA10 USART1、PA13/PA14 SWD、PA15/PB3/PB4 JTAG；STM32F030R8 避开 PA5 LED、PA2/PA3 USART2（板载 VCP）、PA13/PA14 SWD，可用 PB12/PB13/PB14 等（以 Nucleo 丝印/参考手册为准）。

**关键命令**

```powershell
python mcu.py build   -Target stm32
python mcu.py flash   -Target stm32
python mcu.py monitor -Target stm32 -Port COMx
```

（ESP32 同理，把 `-Target` 换成 `esp32` 并加上 `-Port`。）

**完成标准**：快速按 20 次，计数正确、没有连跳；按住 2 秒只加 1；LED 翻转与串口打印一致。

---

## 阶段 4 定时器与 PWM

**目标**：用硬件定时器提供稳定时基和 PWM，不再用阻塞延时安排一切。

**练习**
- 时基：配一个 1ms 周期的定时器中断，ISR 里只做 `ms++`；主循环用 `ms` 每 1000ms 打印一次，和秒表对比 30 秒。保留阶段 3 的按键响应，证明主循环没有被 delay 卡住。
- PWM：STM32 用 TIM 通道 PWM（HAL 的 `HAL_TIM_PWM_Start` 等）驱动 LED 做呼吸灯；ESP32 用 LEDC（Arduino 的 `ledc*`/`analogWrite` 或 ESP-IDF 的 LEDC 驱动）。占空比从 0 线性扫到最大再回 0，PWM 周期约 1–10ms。

**关键命令**

```powershell
python mcu.py build   -Target stm32
python mcu.py flash   -Target stm32
python mcu.py monitor -Target stm32 -Port COMx
```

**完成标准**：30 秒打印约 30 行（±1 行）；呼吸灯渐变肉眼可见、不闪；按按键仍能即时响应。

---

## 阶段 5 ADC

**目标**：把模拟电压变成数字量，理解分辨率、参考电压和输入量程。

**练习**
- 用 10kΩ 电位器分压（两端接 3.3V / GND，中间抽头接 ADC 脚），或光敏/热敏电阻分压。读 ADC 原始值（12-bit，0–4095），换算成 0–1000 打印，同时在串口用 `#` 画一个文本条。
- 引脚：STM32F103 用 ADC1 通道（如 PA0/PA1，以 [stm32.md](stm32.md) 为准）；ESP32 用 ADC1（GPIO32–39，其中 GPIO34–39 仅输入；WiFi 会占用 ADC2，优先 ADC1）。输入电压不得超过 3.3V。
- 用万用表量抽头电压，与串口换算值对照。

**关键命令**

```powershell
python mcu.py build   -Target stm32
python mcu.py flash   -Target stm32
python mcu.py monitor -Target stm32 -Port COMx
```

**完成标准**：旋到两端时读数接近 0 和 4095；中间单调平滑；换算电压与万用表读数误差在 1–2% 以内（ADC 精度有限，不必追求 0.1%）。

---

## 阶段 6 I2C 与 SPI

**目标**：会初始化和使用同步总线，用超时避免挂死，能对照 datasheet 读寄存器。

**练习**
- I2C 扫描：遍历 7-bit 地址 0x08–0x77，打印收到 ACK 的地址；接 OLED（常见 0x3C）或传感器（0x68 / 0x76）验证。接线：SDA、SCL、GND、3.3V；模块未带上拉时外接 4.7kΩ 上拉到 3.3V。STM32F103 常用 I2C1：PB6(SCL) / PB7(SDA)；ESP32 Arduino 常用 SDA=21 / SCL=22（可在 `Wire.begin` 指定，以 [esp32.md](esp32.md) 为准）。
- 读 ID：读传感器的 `WHO_AM_I` 或器件 ID 寄存器，与 datasheet 对照；每次传输都带超时/错误返回，读不到就打印错误，不要死等。
- SPI：有 W25Q 类 flash 就读 JEDEC ID（通常以 `0xEF` 开头）；没有就从 MOSI 连到 MISO 做回环，发 `0x5A` 应收到 `0x5A`。STM32F103 SPI1：PA5(SCK) / PA6(MISO) / PA7(MOSI) / PA4(CS)；ESP32 VSPI：GPIO18(SCK) / GPIO19(MISO) / GPIO23(MOSI) / GPIO5(CS)（以平台文档为准）。

**关键命令**

```powershell
python mcu.py build   -Target stm32
python mcu.py flash   -Target stm32
python mcu.py monitor -Target stm32 -Port COMx
```

**完成标准**：扫描稳定出现预期地址；无设备时不卡死；读出的 ID 与手册一致；拔掉传感器后程序报错/重试而不是死机。

---

## 阶段 7 中断

**目标**：理解 ISR 上下文、`volatile` 共享变量，以及中断与主循环的分工。

**练习**
- 按键改用外部中断（STM32：EXTI + `HAL_GPIO_EXTI_Callback`；ESP32：`attachInterrupt` 或 GPIO ISR）检测下降沿。ISR 里只置标志或计数，消抖、LED、打印全部放主循环。
- 再用定时器中断翻转 LED，主循环保持串口打印，确认两边互不卡死。

**关键命令**

```powershell
python mcu.py build   -Target stm32
python mcu.py flash   -Target stm32
python mcu.py monitor -Target stm32 -Port COMx
```

**完成标准**：快速按键不丢事件；按键时串口/呼吸灯不被卡住；能解释为什么 ISR 里不做 `printf`、不延时、不调用 `HAL_Delay`；共享变量加 `volatile`（STM32 上多字节共享数据还要注意并发读，ESP32 用原子/临界区）。

---

## 阶段 8 RTOS

**目标**：多任务、任务间通信和阻塞让出 CPU；知道栈、优先级、队列各自解决什么问题。

**练习**
- ESP32（FreeRTOS，Arduino 和 ESP-IDF 都自带）：任务 A 每 500ms 翻转 LED，任务 B 每 1s 读按键并把事件放进队列，任务 C 收事件并打印。用 `vTaskDelay` 而不是空循环；串口打印各任务的运行计数。
- STM32（选做）：F103/F030 示例都是 STM32Cube HAL。F030 只有 8KB RAM，建议先在它上面用"SysTick 毫秒时基 + 主循环状态机"实现事件驱动，理解资源限制；F103 资源更宽裕，之后再考虑 FreeRTOS/CMSIS-RTOS。

**关键命令**

```powershell
python mcu.py build   -Target stm32
python mcu.py flash   -Target stm32
python mcu.py monitor -Target stm32 -Port COMx
```

（ESP32 同理，把 `-Target` 换成 `esp32` 并加上 `-Port`。）

**完成标准**：任务互不阻塞（LED 节奏与打印节奏同时稳定）；能说出任务栈给多少、优先级如何影响调度；队列满/空时任务按设计阻塞或丢事件。

---

## 阶段 9 工程化、调试与下一步

**目标**：把示例变成自己的工程，掌握基本定位手段和版本管理，选定深入方向。

**练习**
1. 建自己的工程：复制示例目录，改 `src` 和 `platformio.ini`，用 `-Project` 指向它。

```powershell
New-Item -ItemType Directory -Force projects\my-stm32 | Out-Null
Copy-Item examples\stm32-blink\platformio.ini projects\my-stm32
Copy-Item -Recurse examples\stm32-blink\src projects\my-stm32\src
python mcu.py build -Target stm32 -Project projects\my-stm32
python mcu.py flash -Target stm32 -Project projects\my-stm32
```

不指定 `-Env` 时由 PlatformIO 使用 `platformio.ini` 的默认 env（`default_envs`，未设置时取第一个 `[env:...]`）；有多个 env 时显式加 `-Env <name>`。

2. 定位手段：`python mcu.py detect` 看端口和探针；用 SWD 读寄存器确认程序在跑。示例的 PC13 对应 `GPIOC->ODR` 地址 `0x4001100C`，bit13 每 500ms 翻转：

```powershell
python tools\pyocd_shim.py commander -t stm32f103rc -M attach -c "go" -c "sleep 600" -c "read32 0x4001100C" -c "sleep 600" -c "read32 0x4001100C" -c "sleep 600" -c "read32 0x4001100C" -c "sleep 600" -c "read32 0x4001100C"
```

统一显式传 `-M attach`，并在命令里先 `-c "go"`。只读两次（600ms 间隔）可能碰巧相同；至少读 4 次（推荐 6–7 次），看到 `0x2000` / `0x0000` 交替就说明 blink 在跑（bit13 为 0 时 LED 亮）。若 `status` 显示 Halted（例如之前 `-Method pyocd` 烧录跳过写入后留下的状态），先 `-c "go"` 或执行 `python tools\pyocd_shim.py reset -t stm32f103rc`；`-Method pyocd` 烧录后也先确认 Running 再采样。`python -m platformio debug` 可做 GDB 调试，属于可选扩展，不是本 kit 的主流程；pyOCD commander 里的文件路径要用正斜杠，且 `sleep` 的单位是毫秒（见 troubleshooting）。

3. 版本管理：kit 根目录已有 `.gitignore`（忽略 `**/.pio/` 等），直接初始化仓库即可；如果 git 还没配置身份，先设置（仓库级即可）：

```powershell
git config user.name "Your Name"
git config user.email "you@example.com"
git init
git add .
git commit -m "stage 9: own project builds"
```

每个阶段结束提交一次；`backups\` 里的原始 flash 备份保留好。

4. 选方向（先做完阶段 5–7 再换框架，别反复横跳）：
   - ESP32：ESP-IDF（默认 env `esp32dev`，官方组件、更贴近芯片）或 Arduino（`-Env esp32dev-arduino`，上手快；本机已安装框架并验证，换机器/重装时首次需联网下载框架）。
   - STM32：继续 STM32Cube HAL，或转裸机/LL 寄存器；F030（Cortex-M0、64KB/8KB）适合练资源受限设计，F103（Cortex-M3）适合练更多外设/中断。
   - 之后按兴趣深入：DMA、低功耗、Bootloader/OTA、CAN/I2S、用逻辑分析仪/示波器看波形、RTOS 源码、阅读参考手册和数据手册。

**完成标准**：不碰示例目录也能 build/flash/monitor 自己的工程；`git log` 里有阶段提交；能用 `detect`、寄存器读、串口三种手段说清"程序有没有跑、跑到哪"。

---

## 卡住时的固定顺序

1. `python mcu.py detect`：端口和探针在不在。
2. `python mcu.py doctor`：工具链缺什么。
3. 看本次操作的终端输出，对照 [troubleshooting.md](troubleshooting.md) 的症状。
4. 平台细节（引脚、框架、接线）查 [stm32f030.md](stm32f030.md) / [stm32.md](stm32.md) / [esp32.md](esp32.md)。
5. 每次只改一个变量：重新 build → flash → 观察，再走下一步。
