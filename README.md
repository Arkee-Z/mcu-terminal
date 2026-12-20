# ESP32 / STM32 纯终端路线

GitHub：<https://github.com/Arkee-Z/mcu-terminal>（public；原始固件 `.bin` 备份不入库，见 [backups/README.md](backups/README.md)）

不打开 IDE：在 PowerShell 里完成「写代码 → 编译 → 烧录 → 串口监视」。这个目录是一套可直接运行的嵌入式纯终端工作台：

- **统一入口**：[`mcu.cmd`](mcu.cmd) / [`mcu.ps1`](mcu.ps1)（检测、编译、烧录、串口监视、清理）
- **三个示例工程**：[`examples/stm32f030r8-blink`](examples/stm32f030r8-blink/)（NUCLEO-F030R8，STM32Cube HAL，板载 VCP 串口）、[`examples/stm32-blink`](examples/stm32-blink/)（STM32F103 中容量板，STM32Cube HAL）、[`examples/esp32-blink`](examples/esp32-blink/)（PlatformIO + ESP-IDF，另带 Arduino 环境）
- **路线与实操**：[`docs/route.md`](docs/route.md)（从点灯到 RTOS 的分阶段路线）、[`docs/stm32f030.md`](docs/stm32f030.md)、[`docs/stm32.md`](docs/stm32.md)、[`docs/esp32.md`](docs/esp32.md)、[`docs/troubleshooting.md`](docs/troubleshooting.md)

## 当前验证状态（2026-12-21，本机实测）

| 项目 | 状态 | 说明 |
|---|---|---|
| STM32F103 构建 + 烧录 + 运行 | ✅ 完整验证 | ST-Link V2 + PlatformIO/OpenOCD；`** Verified OK **`；GPIOC->ODR bit13 实测在 `0x2000`/`0x0000` 之间翻转，见 [stm32.md](docs/stm32.md) §6 |
| STM32F103 固件备份 / 恢复 | ✅ 已验证 | 64KB 原固件已备份；OpenOCD 恢复后回读 SHA256 完全一致，然后再烧回 blink |
| STM32F030R8（NUCLEO-F030R8）构建 + 烧录 + 运行 | ✅ 完整验证 | 板载 ST-Link V2-1；首次构建 195.43 s（含安装 CubeF0），增量 0.97 s；Flash 3100/65536 B、RAM 180/8192 B；OpenOCD `Verified OK`，COM8（板载 VCP）输出 banner + `LED ON/LED OFF`。见 [stm32f030.md](docs/stm32f030.md) |
| STM32F030R8 备份 / 恢复 | ✅ 已验证 | 64KB 原始测试固件备份；OpenOCD 写回 + 回读 SHA256 一致，然后烧回 blink |
| ESP32 构建（普通 PowerShell） | ✅ 已验证 | 全新 ASCII 副本 `C:\mcu\esp32-blink`：首次 **141 s**、增量 4.41 s；产物 `firmware.bin` 147952 B、`merged-idf.bin` 213488 B。kit 中文路径直接构建会被 CLI 快速拦截并提示复制到 ASCII 路径（原因见 [esp32.md](docs/esp32.md) §9.1） |
| ESP32 真机烧录 / 串口 / monitor | ✅ 已验证 | `COM7`（CP210x `10C4:EA60`），`ESP32-D0WD-V3` rev3.1，MAC `f4:2d:c9:71:3b:68`；PlatformIO upload 与 esptool 合并镜像直刷均成功；串口输出 `ESP-IDF blink...` + `LED ON/LED OFF`；交互式 monitor 正常 |
| ESP32 Arduino env | ⛔ 未验证 | `framework-arduinoespressif32` 未安装；本次只验证了默认 ESP-IDF env |
| STM32F103 串口 monitor | ⛔ 未验证 | ST-Link V2 没有虚拟串口；需外接 3.3V USB-UART，示例也只闪灯不打印 |
| 多 ST-Link 探针 | ✅ F030 自动选择；F103 默认流程已复测 | 本机同时连接 Nucleo 的 ST-Link V2-1 和 F103 的 ST-Link V2；F030 示例的 `upload_command` 自动选中 Nucleo；F103 默认 PlatformIO 上传同时复测成功（顺序变化时见 [troubleshooting.md](docs/troubleshooting.md)） |

> 当前状态：三块板子都在运行 blink——STM32F103（PC13）、NUCLEO-F030R8（PA5 + COM8 串口）、ESP32（GPIO2 + COM7 串口）。原始固件备份只在本地 [`backups/`](backups/)（`*.bin` 被 `.gitignore` 排除，**不随公开仓库发布**）；需要还原时，STM32F103 执行 `.\mcu.cmd flash -Target stm32 -Firmware backups\stm32f103rc-64k-original-20261220-225446.bin`（走 OpenOCD，不做 mass erase）；STM32F030R8 的恢复用 [backups/README.md](backups/README.md) 里的显式探针 OpenOCD 命令。**覆盖一块新板子前，请先自己备份。**

## 快速上手

在 kit 根目录（`mcu-terminal\`）打开 PowerShell：

```powershell
.\mcu.cmd doctor                 # 检查 Python / PlatformIO / esptool / pyOCD / OpenOCD / 示例
.\mcu.cmd detect                 # 列出串口和调试探针
.\mcu.cmd build -Target stm32    # 编译 examples\stm32-blink (F103)
.\mcu.cmd flash -Target stm32    # 经 ST-Link 烧录（不需要 -Port）
```

NUCLEO-F030R8（本机板载 VCP 是 `COM8`，烧录会自动选择 Nucleo 的 ST-Link；不需要外接 USB-UART）：

```powershell
.\mcu.cmd build   -Target stm32 -Project examples\stm32f030r8-blink
.\mcu.cmd flash   -Target stm32 -Project examples\stm32f030r8-blink
.\mcu.cmd monitor -Target stm32 -Port COM8 -Project examples\stm32f030r8-blink -Baud 115200
```

ESP32（本机实测 `COM7`，请换成你的 USB-UART 口）：

```powershell
# 在普通 PowerShell 窗口运行（不要用 DSH 沙箱）；ESP-IDF 工程需在纯 ASCII 路径构建
Copy-Item -Recurse examples\esp32-blink C:\mcu\esp32-blink
.\mcu.cmd detect
.\mcu.cmd build   -Target esp32 -Project C:\mcu\esp32-blink
.\mcu.cmd flash   -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink
.\mcu.cmd monitor -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink -Baud 115200

# 也可以直接用已生成的合并镜像直刷（不用重新构建）
.\mcu.cmd flash -Target esp32 -Port COM7 -Method esptool -Firmware examples\esp32-blink\merged-idf.bin -Address 0x0
```

> 本机 kit 目录含中文（`...\文档\...`）。ESP-IDF 的 CMake 会把中文路径写进 `build.ninja`（GBK），PlatformIO 按 UTF-8 读取会报 `UnicodeDecodeError`；`mcu.ps1` 现在会在普通终端里**快速拦截**并提示复制到 ASCII 路径（`-Project C:\mcu\esp32-blink`）。实测的干净构建、烧录、串口与 monitor 记录在 [docs/evidence/esp32-normal-terminal-verification.md](docs/evidence/esp32-normal-terminal-verification.md)。

> **为什么用 `.\mcu.cmd` 而不是 `.\mcu.ps1`**：本机 PowerShell 执行策略禁止运行未签名 `.ps1`（`Get-ExecutionPolicy -List` 全部 `Undefined`）。`mcu.cmd` 只对本次进程临时加 `-ExecutionPolicy Bypass`，不修改系统策略。若你的机器允许本地脚本，也可以直接 `.\mcu.ps1 ...`，参数完全相同。

## 命令速查

| 命令 | 作用 |
|---|---|
| `.\mcu.cmd doctor` | 检查 Python 3、PlatformIO、esptool、pyOCD、OpenOCD、示例工程、串口、探针 |
| `.\mcu.cmd detect` | 列出 USB/UART 串口（自动跳过蓝牙口）和 pyOCD 调试探针 |
| `.\mcu.cmd build -Target esp32\|stm32 [-Project <dir>] [-Env <name>]` | 用 PlatformIO 编译；默认工程为 `examples\<target>-blink`。ESP-IDF 工程路径含非 ASCII（如本 kit 的中文路径）时会被快速拦截并提示改用 ASCII 路径 + `-Project` |
| `.\mcu.cmd build -Target stm32 -Project examples\stm32f030r8-blink` | 编译 NUCLEO-F030R8 示例（env `nucleo_f030r8`） |
| `.\mcu.cmd flash -Target stm32 -Project examples\stm32f030r8-blink` | 烧录 NUCLEO-F030R8：PlatformIO upload 调用自定义脚本，自动选择能识别 F030 的 ST-Link；不需要 `-Port`；不要用 `-Method openocd`/`-Method pyocd`（未适配） |
| `.\mcu.cmd flash -Target stm32` | F103 默认方式：PlatformIO upload → OpenOCD + ST-Link（可靠，整片安全） |
| `.\mcu.cmd flash -Target stm32 [-Method openocd] -Firmware <file>` | 直接 OpenOCD 烧录 `.elf/.bin/.hex`；`.bin` 默认地址 `0x08000000`；用于恢复备份 |
| `.\mcu.cmd flash -Target stm32 -Method pyocd` | 有限备用：读寄存器/小 ELF 方便；**不要用于整片恢复或 chip erase** |
| `.\mcu.cmd flash -Target esp32 -Port COMx [-Project <dir>]` | 默认 PlatformIO upload；默认 env 是 ESP-IDF；在普通 PowerShell + ASCII 工程下已验证（本机 COM7） |
| `.\mcu.cmd flash -Target esp32 -Port COMx -Method esptool -Firmware <merged.bin> -Address 0x0` | 用 esptool 直刷合并镜像（不经过 PlatformIO 构建）；已用 213488 B 合并镜像实机验证（9 s） |
| `.\mcu.cmd monitor -Target esp32\|stm32 -Port COMx [-Baud 115200]` | PlatformIO `device monitor`，**需要交互式终端**（普通 PowerShell 窗口）；ESP32（COM7）与 NUCLEO-F030R8（COM8，板载 VCP）已实测；STM32F103 需外接 USB-UART（未实测）；`Ctrl+C` 退出 |
| `.\mcu.cmd clean -Target esp32\|stm32 [-Env <name>]` | 只删 `.pio` 构建产物，不擦芯片；ESP32 默认只清当前 env，清另一个 env 加 `-Env esp32dev-arduino`，或删 `.pio\build` |
| `-AllowSandbox` | 可选开关：在 DSH 沙箱里强行尝试 ESP-IDF 构建（默认会被 CLI 提前拦截并给出说明；当前沙箱里尝试仍会卡住） |

ESP-IDF 工程必须在**纯 ASCII 路径**构建：本 kit 位于 `...\文档\...`，所以推荐先 `Copy-Item -Recurse examples\esp32-blink C:\mcu\esp32-blink`，后续 build/flash/monitor 都加 `-Project C:\mcu\esp32-blink`。Arduino env（`-Env esp32dev-arduino`）不走 CMake，不需要这个处理；但它尚未安装框架/未验证。

参数细节：`-Target` 对 build/flash/monitor/clean 必填；`-Port` 用于 ESP32 flash/monitor 与 STM32 monitor；`-Env` 覆盖 `platformio.ini` 里的第一个 `[env:...]`（ESP32 切 Arduino 用 `-Env esp32dev-arduino`；NUCLEO-F030R8 只有一个 env `nucleo_f030r8`）；`-Project` 指向自己的 PlatformIO 工程；`-Method` 见上表；`-Baud` 只影响 monitor；`-Firmware` 只配直刷后端（ESP32 esptool / STM32 openocd，默认；或 STM32 pyocd）；`-Mcu` 只影响 STM32 pyocd（默认 `stm32f103rc`，F030 不适用）。完整帮助：`.\mcu.cmd help`。

**多 ST-Link 探针**：本机同时连着两个 ST-Link。F030 示例的 `upload_command` 会用 `tools\pyocd_shim.py list` 找到能识别 STM32F030 的探针并显式 `adapter serial`；可用环境变量 `MCU_STLINK_SERIAL=<serial>` 覆盖（多个同型号板时）。F103 默认流程目前依赖 OpenOCD 默认选到的探针（本机实测选中 F103 的 ST-Link）；换 USB 口后若选错，请先断开另一个 ST-Link 或参考 [troubleshooting.md](docs/troubleshooting.md) 的多探针一节。

## 目录结构

```text
mcu-terminal\
├─ mcu.cmd / mcu.ps1              统一命令入口（.cmd 仅按进程绕过执行策略）
├─ tools\
│  ├─ pyocd_shim.py               pyOCD + prettytable 3.19 兼容包装（不要直接运行 pyocd）
│  ├─ list_serial.py              mcu.ps1 用的串口枚举（JSON）
│  └─ pio_sandbox\sitecustomize.py  ~/.platformio 不可写时的 PlatformIO 兼容层
├─ examples\
│  ├─ stm32f030r8-blink\          nucleo_f030r8 + STM32Cube HAL + USART2 VCP（已实机验证）
│  │  └─ tools\flash-stm32f030.ps1 自动选择 ST-Link 探针后 OpenOCD 烧录
│  ├─ stm32-blink\                bluepill_f103c8 + STM32Cube HAL（已实机验证）
│  └─ esp32-blink\                esp32dev = ESP-IDF 默认；esp32dev-arduino = Arduino
├─ backups\                       原始 64KB STM32 Flash（*.bin 仅本地，不入库）+ README + SHA256SUMS
├─ docs\
│  ├─ route.md                    学习/开发路线（阶段 0–9）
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
- **STM32 烧录用 PlatformIO/OpenOCD**：ST-Link + SWD，日志里看 `** Verified OK **` 和 `** Resetting Target **`。F103 直接恢复备份走 OpenOCD（`-Method openocd`），按 64KB/1KB 页正确擦写；F030 用自带 `upload_command` 自动选探针后走 OpenOCD `board/st_nucleo_f0.cfg`，备份恢复用 [backups/README.md](backups/README.md) 的显式探针命令。
- **多 ST-Link 探针**：Nucleo 的板载 ST-Link V2-1 和 F103 的独立 ST-Link V2 同时连接时，OpenOCD 默认探针可能选错。F030 示例的 `tools\flash-stm32f030.ps1` 会逐个用 `adapter serial` 试到能识别 STM32F030 的探针；`MCU_STLINK_SERIAL` 可覆盖。F103 的默认路径本次复测仍正常。
- **F030 的串口**：NUCLEO-F030R8 的板载 ST-Link VCP 直接连 USART2（PA2/PA3），因此不需要外接 USB-UART；示例同时打印 `LED ON/LED OFF` 方便验证。
- **pyOCD 只作只读/小 ELF 备用**：pyOCD 0.47.0 内置的 F103 目标只有 `stm32f103rc`（256KB/2KB 页），而本板实测是 64KB/1KB 页；用它整片恢复会失败并留下未擦干净的页。详见 [stm32.md](docs/stm32.md) §7。
- **pyOCD 兼容包装**：本机 pyOCD 0.47.0 + prettytable 3.19.0 会报 `Invalid value for hrules`。`tools\pyocd_shim.py` 只在本进程把旧常量映射成枚举，不改已安装的包。
- **ESP32 默认 ESP-IDF**：本机已装 `espressif32` 平台、`framework-espidf 6.1.1` 和 xtensa 工具链，默认 env 不需要联网；已在普通 PowerShell + ASCII 工程下实测构建/烧录/串口。Arduino 环境需要首次下载约 1GB 的框架/工具链，本次未安装、未验证。
- **ESP32 中文路径保护**：kit 路径含中文，CMake 生成的 `build.ninja` 会带 GBK 字节，而 PlatformIO 的 ESP-IDF builder 按严格 UTF-8 读取（`0xce`/`UnicodeDecodeError`）。`mcu.ps1` 检测到 ESP-IDF + 非 ASCII 工程路径时会**快速失败**并给出复制到 ASCII 路径的命令；实测用 `C:\mcu\esp32-blink` 成功。Arduino env 不受此问题影响。
- **DSH 沙箱兼容**：若 `~/.platformio` 不可写，`mcu.cmd` 会自动启用 `tools\pio_sandbox`，把 PlatformIO 缓存重定向到 `.pio-state\` 并屏蔽包锁文件；普通终端不会启用。注意：ESP-IDF 的 CMake/Ninja 在 DSH 沙箱中无法启动 `cmd.exe`，所以 ESP32 构建需在沙箱外运行；`mcu.cmd` 会在默认 ESP-IDF 构建前直接拦截并提示，避免卡死。
- **备份优先**：覆盖 STM32 前已把原始 64KB Flash 备份到 `backups\`（F103 与 F030 各一份），并实测可完整恢复。任何整片擦除/option bytes 操作都不在本流程内。原始固件 `.bin` 含厂商演示/测试程序，**不提交到公开 GitHub 仓库**；仓库只保留哈希与说明。

## 路线与文档

| 文档 | 内容 |
|---|---|
| [docs/route.md](docs/route.md) | 阶段 0 环境与第一性原理 → 1 Blink → 2 UART → 3 GPIO 输入 → 4 定时器/PWM → 5 ADC → 6 I2C/SPI → 7 中断 → 8 RTOS → 9 工程化/调试/方向选择；每阶段有目标、练习、命令和“完成标准” |
| [docs/stm32f030.md](docs/stm32f030.md) | NUCLEO-F030R8：板载 ST-Link/VCP、多探针自动选择、build/flash、COM8 串口/monitor、备份恢复、与 F103 的差异 |
| [docs/stm32.md](docs/stm32.md) | STM32F103：工具自检、SWD 接线、build/flash、SWD 运行证据、pyOCD 限制、备份与恢复、串口说明、坑位表 |
| [docs/esp32.md](docs/esp32.md) | ESP32 env 选择、ASCII 路径与中文路径保护、构建/烧录/串口/monitor 实测、Arduino 切换、esptool 直刷/合并镜像、BOOT/EN、CP2102/CH340 驱动 |
| [docs/troubleshooting.md](docs/troubleshooting.md) | 无 COM 口/驱动、端口占用、pyOCD hrules、UnicodeDecodeError、ESP32 BOOT、ST-Link、板型选错、烧录/校验、monitor 乱码、`pio` vs `python -m platformio`、沙箱/临时目录、中文/OneDrive 路径、执行策略等 |
| [docs/evidence/README.md](docs/evidence/README.md) | 关键终端输出副本：STM32F103（构建/烧录/SWD/恢复回读）、STM32F030R8（构建/烧录/串口/恢复）、ESP32（普通 PowerShell 构建/烧录/串口/monitor/合并镜像）及沙箱/Unicode 调查记录 |

STM32F103 实测结论（证据见 [stm32.md](docs/stm32.md)）：

- 芯片：`DBGMCU_IDCODE @ 0xE0042000 = 0x00006410`（STM32F10x 中容量），Flash 容量 `@ 0x1FFFF7E0 = 0xFFFF0040` → 64KB；工程按 `bluepill_f103c8` 板级定义构建。**板子不一定是 Blue Pill，不能据此断定是 F103C8T6**；PC13 是常见接法，实物 LED 引脚未核对。
- 构建：Flash `1192 / 65536 B (1.8%)`，RAM `44 / 20480 B (0.2%)`；清空后首次 4.17s（PlatformIO 计时），增量约 1.0s。
- 烧录：`.\mcu.cmd flash -Target stm32` → OpenOCD 0.12.0，`** Verified OK **`，约 1.9s（PlatformIO 计时）；未 mass erase。
- 运行证据：`GPIOC->ODR (0x4001100C)` bit13 在 `0x00002000` 与 `0x00000000` 之间交替（7 次采样 @600ms）；`GPIOC_CRH = 0x44244444`（PC13 推挽输出）；内核 Running。
- 备份：`backups\stm32f103rc-64k-original-20261220-225446.bin`，65536 B，SHA256 `9CA0BBC9CB5998E0D352B0F92B7B03D32E4B22AAE415C8BC64DD208BBA1A3650`；恢复后回读哈希一致。
- 原固件是 Keil MCBSTM32 的 USB MSD 演示（非生产固件），所以允许覆盖。

STM32F030R8 实测结论（证据见 [stm32f030.md](docs/stm32f030.md) 与 [docs/evidence/README.md](docs/evidence/README.md)）：

- 硬件：NUCLEO-F030R8（STM32F030R8T6，Cortex-M0，64KB/8KB）；板载 ST-Link V2-1（`0483:374B`，唯一 ID `066CFF343339415043225136`），VCP = `COM8`（USART2 = PA2/PA3，115200 8N1）。
- 构建：`build -Target stm32 -Project examples\stm32f030r8-blink`；首次 195.43 s（含自动安装 `framework-stm32cubef0`），增量 0.97 s；Flash `3100/65536 B (4.7%)`、RAM `180/8192 B (2.2%)`。
- 烧录：`flash -Target stm32 -Project examples\stm32f030r8-blink`；自定义 upload 步骤自动选到 Nucleo 探针，OpenOCD `board/st_nucleo_f0.cfg` → `device id = 0x20006440`、`flash size = 64 KiB`、`** Verified OK **`。
- 串口：`monitor -Target stm32 -Port COM8 -Project examples\stm32f030r8-blink` 输出 `STM32F030R8 blink: ...`、`LED ON`/`LED OFF`；`stm32f030-serial.log` 里有完整 banner。
- 备份：`backups\stm32f030r8-64k-original-20261221-002201.bin`（SHA256 `E588684F…C4B6`）；OpenOCD 写回 + 回读 SHA256 一致，后再烧回 blink。原内容为出厂测试固件（非生产）。
- 注意：F030 请用默认 `-Method pio`；`-Method openocd`（CLI 直刷按 F103 硬编码）与 `-Method pyocd`（无 F030 内置目标）不适用。

ESP32 实测结论（证据见 [docs/evidence/esp32-normal-terminal-verification.md](docs/evidence/esp32-normal-terminal-verification.md)）：

- 硬件：`COM7`（CP210x `USB VID:PID=10C4:EA60`），`ESP32-D0WD-V3` rev3.1，40MHz 晶振，MAC `f4:2d:c9:71:3b:68`；boot 日志显示 4MB Flash。
- 构建：ASCII 副本 `C:\mcu\esp32-blink`，`.\mcu.cmd build -Target esp32 -Project C:\mcu\esp32-blink` 全新构建 **141 s**、增量 4.41 s；`firmware.bin` 147952 B、`firmware.elf` 3022172 B、`bootloader.bin` 25904 B、`partitions.bin` 3072 B。
- 合并镜像：`merge-bin` 生成 213488 B `merged-idf.bin`，SHA256 `2D51C2AB…43C5E3`；已放在 `examples/esp32-blink/merged-idf.bin` 和 `docs/evidence/`。
- 烧录：PlatformIO upload（`flash -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink`）exit 0（本次 170.8 s）；esptool 合并镜像直刷（`-Method esptool -Firmware merged-idf.bin -Address 0x0`）exit 0（9 s）。两种路径之后串口都输出 `ESP-IDF blink: LED on GPIO2...`、`target=esp32, cores=2`、`LED ON/LED OFF`。
- monitor：交互式 `.\mcu.cmd monitor -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink` 实测输出完整启动日志和 LED ON/OFF（注意它需要交互式终端；管道/重定向 stdin 会被 PlatformIO 拒绝）。
- 未验证：Arduino env（框架未安装）；LED 实物是否确在 GPIO2（代码与串口已确认 GPIO2 在翻转，实物 LED 需肉眼/原理图确认）。

## 清理与还原

```powershell
# 只清理 STM32F103 构建产物（不擦芯片）
.\mcu.cmd clean -Target stm32

# 清理 NUCLEO-F030R8 构建产物
.\mcu.cmd clean -Target stm32 -Project examples\stm32f030r8-blink

# 还原 STM32F103 原始 64KB 固件（仅当本地存在备份文件；OpenOCD 直接烧录，自动校验和复位）
.\mcu.cmd flash -Target stm32 -Firmware backups\stm32f103rc-64k-original-20261220-225446.bin

# 想回到 blink：再烧一次示例
.\mcu.cmd flash -Target stm32

# NUCLEO-F030R8 的备份恢复用显式探针 OpenOCD 命令，见 backups/README.md §2
# 重新烧回 F030 blink：
.\mcu.cmd flash -Target stm32 -Project examples\stm32f030r8-blink

# ESP32 的构建副本在 C:\mcu\esp32-blink；不需要时可整个删除，不影响 kit 源码
Remove-Item -Recurse -Force C:\mcu\esp32-blink
```

- 沙箱回退产生的 `.pio-state\` 是可删缓存；已删掉不会影响源码或备份。`examples\stm32-blink\.pio\`、`examples\stm32f030r8-blink\.pio\` 是构建输出（已写入 `.gitignore`）；ESP32 的构建输出在 ASCII 副本 `C:\mcu\esp32-blink\.pio\`，`examples\esp32-blink\.pio\` 不存在（kit 路径不允许 ESP-IDF 构建）。
- `examples\esp32-blink\merged-idf.bin` 是本次验证生成的合并镜像（213488 B）；重新构建后可按 [esp32.md](docs/esp32.md) §4.2 重新生成。
- **原始固件备份 `backups\*.bin` 只保留在本地，不随公开 GitHub 仓库发布**（`.gitignore` 已排除；哈希记录在 [backups/SHA256SUMS.txt](backups/SHA256SUMS.txt)）。从 GitHub 克隆后这些恢复命令没有本地备份可烧；请先备份自己的板子。
- 不要把 `-Method pyocd` 当作 F103 恢复手段；不要用 chip erase / mass erase / option bytes 排错。详见 [docs/stm32.md](docs/stm32.md) §7、§9 与 [docs/troubleshooting.md](docs/troubleshooting.md) §8。

## 还没有验证 / 可选项

1. **ESP32 Arduino env**：`-Env esp32dev-arduino` 未验证；本机 `framework-arduinoespressif32` 未安装，首次构建需联网下载约 1GB。要用它，在普通终端执行 `.\mcu.cmd build -Target esp32 -Env esp32dev-arduino`（工程路径同样建议用 ASCII 副本；Arduino 不走 CMake，路径问题风险较小）。
2. **实物 LED**：三块板子的串口/SWD 都确认了对应 GPIO 在翻转（ESP32 GPIO2、F103 PC13、F030 PA5），但 LED 是否物理接在这些脚/极性需肉眼或原理图确认。串口 `LED ON/LED OFF` 是不依赖 LED 极性的检查。
3. **STM32F103 串口**：如需 monitor/printf，外接 3.3V USB-UART 到 PA9/PA10；`examples\stm32-blink` 只闪灯不打印。NUCLEO-F030R8 的板载 VCP 串口已实测（COM8）。
4. **STM32F103 板子实物**：确认 LED 在 PC13（低电平点亮）；如不是，改 `examples\stm32-blink\src\main.c` 的 `LED_GPIO_PORT` / `LED_PIN` 后重新 build + flash。
5. **F030 的直刷/恢复限制**：`examples\stm32f030r8-blink` 请用默认 `-Method pio`；`-Method openocd`（CLI 直刷按 F103 硬编码）和 `-Method pyocd`（无 F030 目标）不适用。F030 备份恢复用 [backups/README.md](backups/README.md) §2 的显式探针 OpenOCD。
6. **本机已有硬件/路径**：ESP32 在 `COM7`；F030 的 ST-Link VCP 在 `COM8`；F103 的 ST-Link 无 VCP；两个 ST-Link 同时连接。若板子拔掉，`detect` 中对应端口/探针会消失。ESP32 的验证用构建副本 `C:\mcu\esp32-blink` 保留着，可继续使用。
7. **公开仓库**：原始固件备份（`backups/*.bin`）被 `.gitignore` 排除；从 GitHub 克隆后没有这些备份文件，也不含 `.pio` 构建产物。

相关：[docs/route.md](docs/route.md) · [docs/stm32f030.md](docs/stm32f030.md) · [docs/stm32.md](docs/stm32.md) · [docs/esp32.md](docs/esp32.md) · [docs/troubleshooting.md](docs/troubleshooting.md)
