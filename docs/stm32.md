# STM32 纯终端流程（PlatformIO + STM32Cube + ST-Link V2）

配套工程：[`examples/stm32-blink`](../examples/stm32-blink/) · 报错速查：[`troubleshooting.md`](troubleshooting.md) · 学习路线：[`route.md`](route.md)

> 除特别说明外，命令都在 **kit 根目录**（`mcu-terminal\`）执行。`.\mcu.cmd` 与 `.\mcu.ps1` 等价（`mcu.cmd` 只在本进程内设置 ExecutionPolicy Bypass）。
>
> 本文所有“实测”结果来自 2026-12-20 连接在这台机器上的一块 STM32F103 板和 ST-Link V2；关键实测日志已整理到 [`docs/evidence/`](evidence/README.md)，会话临时目录 `.tmp-work\` 不属于交付物。
>
> 本文针对 **STM32F103** 板。新接入的 NUCLEO-F030R8（板载 ST-Link + VCP 串口）见 [stm32f030.md](stm32f030.md)。本机现在同时连接两个 ST-Link，F103 默认流程仍按本文工作；多探针选择见 [troubleshooting.md](troubleshooting.md) §15。

## 0. 实测结论（先看这里）

| 项目 | 实测结果 |
|---|---|
| 探针 | ST-Link V2（USB `VID_0483&PID_3748`）；pyOCD 名称 `STM32 STLink`，唯一 ID `37FF71064E57343676BF1443` |
| 目标芯片 | `DBGMCU_IDCODE` @ `0xE0042000` = `0x00006410` → STM32F10x **中容量**（DEV_ID `0x410`）；Flash 容量 @ `0x1FFFF7E0` = `0xFFFF0040` → **64KB** |
| 板型 | 只能确认是 STM32F103 中容量、64KB Flash；**不能**据此认定是 Blue Pill/F103C8T6。工程使用最接近的现成板级定义 `bluepill_f103c8`（STM32F103xB，64KB Flash / 20KB RAM）。HARDWARE 行里的 `STM32F103C8T6` 来自板级定义，不是实测型号 |
| 原固件 | 备份中可读到 Keil MCBSTM32 的 USB Mass Storage 演示（`This is a USB Memory Device demonstration for the Keil MCBSTM32 Board with ST STM32F103RBT6.`），是演示固件，不是生产固件 |
| 构建 | ✅ `Flash 1192 B / 65536 B (1.8%)`，`RAM 44 B / 20480 B (0.2%)`；清空后首次编译 PlatformIO 计时 4.17 s（含进程启动约 4.9 s） |
| 默认烧录 | ✅ `.\mcu.cmd flash -Target stm32`（`upload_protocol = stlink` → OpenOCD 0.12.0）`** Verified OK **`，PlatformIO 计时 1.83–1.97 s，含启动约 3.6 s |
| 运行证据 | ✅ GPIOC->ODR (`0x4001100C`) bit13 在 `0x00002000` 与 `0x00000000` 之间交替，7 次采样、间隔 600 ms（见 §6） |
| 备份 | `backups\stm32f103rc-64k-original-20261220-225446.bin`，65536 B，SHA256 `9CA0BBC9CB5998E0D352B0F92B7B03D32E4B22AAE415C8BC64DD208BBA1A3650`；两次读取哈希一致；已用 OpenOCD 写回并回读校验一致（见 §9） |
| 串口/monitor | ❌ F103 未实测：ST-Link V2 适配器没有 VCP；本机 COM7 的 CP210x 接的是 ESP32，COM8 是 F030 的 VCP；F103 未外接 USB-UART；示例也只闪灯、不打印（见 §8）。F030 的板载 VCP 串口已实测，见 [stm32f030.md](stm32f030.md) |
| 安全 | 全程未做 mass erase / chip erase，未写 option bytes；结束时只读检查 `0x1FFFF800` = `0xFFFF5AA5`（RDP=`0xA5`，未开读保护） |
| 当前芯片状态 | `examples\stm32-blink` 的 blink 固件（已逐字节核对），内核 Running。原始 Keil 演示固件只在 `backups\` 里，**不在芯片上** |

## 1. 工具版本与目录

```text
mcu-terminal\
├─ mcu.cmd / mcu.ps1                 统一命令行（build / flash / monitor / clean / detect / doctor）
├─ tools\pyocd_shim.py               pyOCD 兼容包装（必须用它，不要直接运行 pyocd）
├─ examples\stm32-blink\             本示例（env: bluepill_f103c8）
│  ├─ platformio.ini
│  └─ src\main.c
├─ backups\                          原始 64KB Flash 备份 + 校验信息
└─ docs\stm32.md
```

本机实测到的版本：

- Python 3.15.2、PlatformIO Core 6.2.0（没有 `pio` 命令，用 `python -m platformio`）
- `ststm32` 平台 20.1.0；`framework-stm32cubef1` 1.8.7；`toolchain-gccarmnoneeabi` 1.70201.0（GCC 7.2.1）；`tool-openocd` 3.1200.7（OpenOCD 0.12.0）
- pyOCD 0.47.0 + prettytable 3.19.0（二者不兼容，必须走 `tools\pyocd_shim.py`）
- 系统里没有 `pio` 在 PATH 上，所以 `mcu.cmd` 会自动退到 `python -m platformio`。

## 2. 接线

### 2.1 ST-Link V2 → STM32（SWD，烧录与取证都用这条）

| ST-Link V2 | STM32 板 | 说明 |
|---|---|---|
| SWDIO | SWDIO（PA13） | 双向数据 |
| SWCLK | SWCLK（PA14） | 时钟 |
| GND | GND | 必须共地 |
| 3V3 | 3V3 | 仅当板子由 ST-Link 供电时接；板子已独立供电时**不要**再接，避免电源冲突 |

- 本流程**不依赖 NRST**：`bluepill_f103c8` 板级定义自带 `reset_config none`，OpenOCD 烧录后的复位走软件复位（日志中的 `** Resetting Target **`）。已实测烧录成功；如果接了 NRST 可以自行改配置，但不需要。
- 只接 SWD 四根线即可；不要把 5V 接到 3.3V 引脚。
- 排针位置以板子丝印为准；接线前断电，确认电源电压。
- 板子上的 `BOOT0` 跳线保持 **0**（从主 Flash 启动），`BOOT1` 也保持 0。`BOOT0=1` 会进系统 bootloader，SWD 仍能烧录，但复位后不会运行你的程序。

### 2.2 串口（可选，本机未接）

- USART1：`PA9` 是 TX，`PA10` 是 RX，115200 8N1。
- 外接 3.3V TTL USB-UART：转接板 RX ← STM32 PA9(TX)，转接板 TX → STM32 PA10(RX)，GND ↔ GND。
- 本 kit 的 ST-Link V2 只有 SWD，没有虚拟串口；本机当前没有给 STM32 外接 USB-UART（COM7 的 CP210x 接的是 ESP32），所以 STM32 的 `monitor` 未实测，详见 §8。

## 3. 工具自检

```powershell
.\mcu.cmd doctor
.\mcu.cmd detect
```

正常应看到：

- Python、PlatformIO 为 OK；pyOCD 为 OK（via `tools\pyocd_shim.py`）；示例 stm32/esp32 存在。
- 调试探针列表中有 `STM32 STLink`，唯一 ID `37FF71064E57343676BF1443`。
- 串口会列出 ESP32 的 COM7（CP210x）并跳过蓝牙 COM3–COM6；STM32 自身没有 USB-UART 属正常（ST-Link 无 VCP）。

手工检查：

```powershell
python -m platformio --version
python tools\pyocd_shim.py list
python tools\pyocd_shim.py --version
```

- 直接运行 `python -m pyocd ...` 会报 `Invalid value for hrules. Must be HRuleStyle.`；**不要直接调用**，用 `mcu.cmd` 或 `tools\pyocd_shim.py`。不要为此降级/覆盖全局包装。
- `python tools\pyocd_shim.py list` 实测输出：

```text
  #   Probe/Board    Unique ID                  Target
--------------------------------------------------------
  0   STM32 STLink   37FF71064E57343676BF1443   n/a
```

> 沙箱/只读环境提示：本工作区里 `~\.platformio` 不可写，直接用 `python -m platformio` 会报
> `PermissionError: ... 'C:\Users\Administrator\.platformio\platforms.lock'`。
> `mcu.cmd` 会自动检测并在本进程启用 `tools\pio_sandbox`：只把可写缓存重定向到 kit 内的 `.pio-state`，
> core/penv/平台/包仍复用 `~\.platformio`，并屏蔽包锁文件；普通用户终端不需要这层处理。详见 §11。

## 4. 示例工程

`examples\stm32-blink\platformio.ini`（已实测可用）：

```ini
[env:bluepill_f103c8]
platform = ststm32
board = bluepill_f103c8
framework = stm32cube
upload_protocol = stlink
debug_tool = stlink
monitor_speed = 115200
```

- `env` 名：**`bluepill_f103c8`**；`framework = stm32cube`；`upload_protocol = stlink`。PlatformIO 实际调用自带的 OpenOCD 0.12.0（`interface/stlink.cfg` + `transport select swd` + `target/stm32f1x.cfg` + `reset_config none`），不是 pyOCD。
- `src\main.c`：`HAL_Init()` 后开启 GPIOC 时钟，把 **PC13** 配成推挽输出；上电先写高（LED 灭），主循环每 **500 ms** 翻转一次。时钟用复位默认的 HSI 8 MHz，`HAL_Delay()` 依赖 SysTick 中断（示例实现了 `SysTick_Handler` 调 `HAL_IncTick()`）。
- **PC13 是按常见 Blue Pill 接法选的**（低电平点亮）。由于板型未最终确认，不能保证实物 LED 一定接在 PC13；见 §6 的说明。若你的板 LED 在别的引脚，改 `LED_GPIO_PORT` / `LED_PIN` 即可。

## 5. 构建

```powershell
.\mcu.cmd build -Target stm32
```

等价的原始命令（普通终端、`~\.platformio` 可写时）：

```powershell
python -m platformio run -d examples\stm32-blink
```

实测输出（节选）：

```text
Processing bluepill_f103c8 (platform: ststm32; board: bluepill_f103c8; framework: stm32cube)
...
RAM:   [          ]   0.2% (used 44 bytes from 20480 bytes)
Flash: [          ]   1.8% (used 1192 bytes from 65536 bytes)
Building .pio\build\bluepill_f103c8\firmware.bin
========================= [SUCCESS] Took 4.17 seconds =========================
```

- 产物：`examples\stm32-blink\.pio\build\bluepill_f103c8\firmware.elf` / `firmware.bin`（bin 1468 字节）。
- 时间：清空 `.pio` 后首次编译 PlatformIO 计时 **4.17 s**（不含进程启动；PowerShell 内测墙钟约 4.9 s）；增量构建约 **1.04 s**（墙钟约 3.6 s）。机器负载不同会有波动。
- 本示例只用到 HAL 的 RCC/GPIO/Cortex 等，链接器 `--gc-sections` 后代码约 1.2KB；Flash 预算按板级定义的 64KB 计算。
- `.\mcu.cmd clean -Target stm32` 只删除 `.pio` 构建产物，**不会擦芯片**；清完需要重新 build + flash。

## 6. 烧录、复位与运行证明

### 6.1 烧录（推荐、可靠路径）

```powershell
.\mcu.cmd flash -Target stm32
```

- STM32 用 ST-Link，**不需要 `-Port`**。
- 实测日志（`mcu.cmd`，2026-12-20）：

```text
CURRENT: upload_protocol = stlink
Uploading .pio\build\bluepill_f103c8\firmware.elf
[stm32f1x.cpu] halted due to debug-request, current mode: Thread
** Programming Started **
Warn : Adding extra erase range, 0x080005bc .. 0x080007ff
** Programming Finished **
** Verify Started **
** Verified OK **
** Resetting Target **
========================= [SUCCESS] Took 1.83 seconds =========================
```

- **`Warn : Adding extra erase range, 0x080005bc .. 0x080007ff` 是正常的页对齐提示**（多擦到 1KB 页边界），不是失败。烧录结束后出现 `** Verified OK **`、`** Resetting Target **`、`[SUCCESS]` 即成功。
- 只擦了需要的 Flash 页，没有 mass erase；没有写 option bytes。
- OpenOCD 从设备读到的信息（在直接 OpenOCD 操作中可见）：`device id = 0x00006410`、`flash size = 64 KiB`。
- 若 OpenOCD 报 `libusb_open() failed with LIBUSB_ERROR_ACCESS`：探针刚被别的 pyOCD/OpenOCD 进程占用，等 1–2 秒重试，或确认没有其他终端/调试器占用 ST-Link。
- 等价原始命令：`python -m platformio run -d examples\stm32-blink -t upload`。
- 用 `.\mcu.cmd flash -Target stm32 -Method openocd -Firmware <file.elf|.bin>` 可以烧指定镜像；`-Firmware` 对 STM32 默认走 OpenOCD（见 §7、§9）。

### 6.2 复位

- 正常烧录流程最后会自动 `** Resetting Target **`，新固件直接运行。
- 手动复位：确认 `BOOT0=0`，按板子 NRST/复位键，或断电再上电。
- 软件复位（不改接线、不按板子）：`python tools\pyocd_shim.py reset -t stm32f103rc`（实测退出码 0，复位后内核 Running、blink 恢复翻转）。它走 Cortex-M 的 AIRCR 复位，不依赖 NRST。
- `pyocd` 烧录后内核可能停住（见 §7）；用上面的 `reset` 或调试会话里的 `-c "go"` 恢复。

### 6.3 怎么证明固件真的在跑（SWD 证据）

示例每 500 ms 翻转 PC13，所以可以用 SWD 读 **GPIOC 输出数据寄存器**，看 bit13 是否在动。硬件寄存器（只读，不会改状态）：

| 寄存器 | 地址 | 实测值 | 含义 |
|---|---|---|---|
| GPIOC_CRH | `0x40011004` | `0x44244444` | bit23:20 = `0x2`：PC13 推挽输出、2MHz（HAL `GPIO_SPEED_FREQ_LOW`） |
| GPIOC_ODR | `0x4001100C` | `0x00002000` ↔ `0x00000000` 交替 | bit13=1：PC13 高（按低电平点亮接法为灭）；bit13=0：PC13 低（亮） |
| Flash 向量表 | `0x08000000` | `0x20005000` `0x08000545` | 初始 SP = 20KB RAM 顶；复位向量在 Flash（Thumb 地址） |

**实测命令**（建议一次多采几次；`sleep` 单位是毫秒）：

```powershell
python tools\pyocd_shim.py commander -t stm32f103rc -M attach -c "go" -c "sleep 600" -c "read32 0x4001100C" -c "sleep 600" -c "read32 0x4001100C" -c "sleep 600" -c "read32 0x4001100C" -c "sleep 600" -c "read32 0x4001100C" -c "sleep 600" -c "read32 0x4001100C" -c "sleep 600" -c "read32 0x4001100C" -c "sleep 600" -c "read32 0x4001100C"
```

实测输出（2026-12-20 23:01:35–23:01:40，会话 4.86 s；含内核状态与 option bytes 只读检查）：

```text
e0042000:  00006410                               |..d.|
1ffff7e0:  ffff0040                               |...@|
08000000:  20005000 08000545                      | .P....E|
40011004:  44244444                               |D$DD|
Core 0 (None):  Running
Successfully resumed device
4001100c:  00002000                               |.. .|
4001100c:  00000000                               |....|
4001100c:  00002000                               |.. .|
4001100c:  00000000                               |....|
4001100c:  00002000                               |.. .|
4001100c:  00002000                               |.. .|
4001100c:  00000000                               |....|
1ffff800:  ffff5aa5 ffffffff ffffffff ffffffff    |..Z.............|
Core 0 (None):  Running
```

另外核对过：`firmware.bin` 的 1468 字节与 Flash `0x08000000` 起的内容逐字节一致（OpenOCD `Verify OK` + pyOCD `cmp` 输出 `All 1468 bytes match.`）。

**关键注意点（实测踩过的坑）**：

1. **一定要显式 `-M attach`**，并在采样前 `-c "go"`。`-M attach` 不会暂停正在运行的内核，但**不会恢复已经暂停的内核**（`st` 会显示 `Halted`）；这时读数冻结，必须 `go` 或 `reset -t stm32f103rc`。内核被 pyOCD flash 或别的调试连接停住时也会这样。
2. 不要依赖不写 `-M` 的默认连接模式。判断内核状态用 `-c "st"`；看到 `Running` 才继续采样。内核运行时不能 `reg pc`（会报 `Core is not halted; cannot read core registers`），这是正常的，不是错误。
3. **两次采样可能碰巧相同**：500 ms 翻转 + 600 ms 间隔时，有些相位会让相邻两次都读到 `0x2000`（实测遇到过一次）。至少采 4 次（推荐 6–7 次）或固定 500 ms 间隔；看到 `0x2000` / `0x0000` 来回交替才算证据。不要只凭两个值相同就断定没运行。
4. 这些读操作只读寄存器/Flash，不会擦写；`savemem` 同理（备份用）。
5. 这组证据证明的是 **PC13 输出在翻转**；由于板型未确认，不能证明实物 LED 一定焊在 PC13 上。若 LED 不亮但 ODR 在翻转，优先核对原理图/LED 引脚（原始固件是 Keil MCBSTM32 演示，板子未必是 Blue Pill），再核对低电平有效。

## 7. pyOCD 直刷：能做，但**不是**通用/整片方案

命令（`mcu.cmd` 会调用 `tools\pyocd_shim.py` + `-t stm32f103rc`）：

```powershell
.\mcu.cmd flash -Target stm32 -Method pyocd
# 或指定镜像
.\mcu.cmd flash -Target stm32 -Method pyocd -Firmware <firmware.elf|.bin> [-Address 0x08000000]
```

实测结果：

- **能烧小 ELF**：我先把 0x08000000 扇区擦掉，再执行 `-Method pyocd`，得到
  `Erased 2048 bytes (1 sector), programmed 2048 bytes (1 page)`，随后核对 1468 字节与 `firmware.bin` 完全一致，程序能跑。
- **内容已相同会跳过写入**：pyOCD 输出 `Erased 0 bytes (0 sectors), programmed 0 bytes (0 pages), identical 2048 bytes (1 page)`，退出码仍是 0。此时并没有真的写 Flash；不要用退出码 0 当“已重写”的证据，强制重写用 `-Method pio`。
- **整片 64KB 恢复会失败**：实测用 pyOCD 写回 `backups\...64k...bin` 报
  `flash program page failure (address 0x08000000; result code 0x1)`，写完回读发现 `0x08000400–0x080007FF` 仍是旧内容。

原因：pyOCD 0.47.0 内置的 F103 目标只有 **`stm32f103rc`**，它按 **256KB 高密度、2KB 页**建模；本板是 **64KB 中容量、1KB 页**。
于是 pyOCD 的“2KB 扇区擦除”实际只擦掉每个 2KB 区间的第一个 1KB（奇数 1KB 留着旧数据），2KB 页编程遇到未擦除的第二个 1KB 就会失败/不可靠。小 ELF 能成功，是因为写入的数据碰巧只覆盖到已擦除或内容相同的区域。

结论：

- **烧录、整片恢复、验证** → 用 PlatformIO/OpenOCD 路径（`-Method pio` 或 `-Method openocd`）；不要用 `-Method pyocd` 做整片 `.bin` 恢复，也不要使用任何 chip erase / mass erase。
- **pyOCD** → 只用于只读调试/证据（`commander`），以及默认路径不可用时的小 ELF 备用。
- `-Mcu` 只能是 `stm32f103rc`；不存在 `stm32f103c8` 这个内置目标，不要乱改。
- `pyocd erase -c/--chip`、`--mass`、`unlock` 这些命令不要执行；本流程只用过 `erase -s 0x08000000`（单扇区）做实验。

## 8. 串口 / monitor（本机未实测）

现状：

- ST-Link V2 适配器**没有虚拟串口**；当前 `python -m platformio device list` 里的 COM7（CP210x）接的是 ESP32，STM32 没有外接 USB-UART。`mcu.cmd detect` 会跳过蓝牙口并显示 COM7。
- `examples\stm32-blink` 只闪灯，**不初始化 USART1、不打印**，所以即使接了串口也不会有输出。
- 因此 `monitor` 和 `printf` 重定向**没有在这台机器上验证**；下面是接线与用法，按需自行接入。

接好 USB-UART 后：

```powershell
.\mcu.cmd monitor -Target stm32 -Port COMx -Baud 115200
```

- `COMx` 换成 `detect` 里看到的 USB-UART 口；`Ctrl+C` 退出。
- 要让示例打印，需要自己加 USART1 初始化（开启 USART1/GPIOA 时钟，PA9 复用推挽输出、PA10 输入，`HAL_UART_Init` 115200 8N1，用 `HAL_UART_Transmit` 发送），或自行实现 `_write`/`fputc` 做 `printf` 重定向。示例没有包含这些代码，这里也不声称已验证。
- 先打开 monitor 再按复位，能看到完整输出。
- 串口参数：115200 8N1，3.3V TTL 电平；TX/RX 交叉、GND 共地；不要用 RS-232 DB9 电平。
- 如果 `-Port` 指向蓝牙口，`monitor` 打不开或没有数据；用 `detect` 里的 USB-UART 口。

## 9. 备份与恢复

> 公开 GitHub 仓库不含原始固件 `backups\*.bin`（`.gitignore` 排除，只保留 `SHA256SUMS.txt` 与说明）；下面的恢复命令仅在本机存在备份文件时可用。克隆仓库后请先按 §9.1 备份自己的板子。

### 9.1 备份（在覆盖之前完成）

- 文件：`backups\stm32f103rc-64k-original-20261220-225446.bin`（65536 字节，基地址 `0x08000000`）
- SHA256：`9CA0BBC9CB5998E0D352B0F92B7B03D32E4B22AAE415C8BC64DD208BBA1A3650`
- 详细说明与校验记录：[`backups/README.md`](../backups/README.md)、`backups\SHA256SUMS.txt`
- 覆盖前我用**两次独立的 `savemem`** 读取，两个 65536 字节文件的 SHA256 完全相同；随后才执行第一次烧录。
- 内容是 Keil MCBSTM32 的 USB Mass Storage 演示（见 §0），判断为演示固件，覆盖在授权范围内；没有发现生产固件/关键 bootloader 的迹象。原固件字符串里的 `STM32F103RBT6` 与实测 64KB 不符，以实测为准。

备份命令（**路径用正斜杠**，见 §11 的 commander 反斜杠陷阱）：

```powershell
python tools\pyocd_shim.py commander -t stm32f103rc -M attach -c "savemem 0x08000000 0x10000 backups/stm32-original.bin"
Get-Item backups\stm32-original.bin | Select-Object Length   # 应为 65536
Get-FileHash backups\stm32-original.bin -Algorithm SHA256
```

### 9.2 恢复

**推荐（kit CLI）**：STM32 的 `-Firmware` 默认走 OpenOCD（`-Method openocd`），按正确页大小擦写并校验：

```powershell
# 在 mcu-terminal 根目录
.\mcu.cmd flash -Target stm32 -Firmware backups\stm32f103rc-64k-original-20261220-225446.bin
```

它封装的就是下面这条手工命令（`program` → `verify` → `reset` → 退出，不做 mass erase）。**手工命令已实测通过**：

```powershell
$bak = (Resolve-Path 'backups\stm32f103rc-64k-original-20261220-225446.bin').Path -replace '\\','/'
$ocd = "$env:USERPROFILE\.platformio\packages\tool-openocd\bin\openocd.exe"
$scripts = "$env:USERPROFILE\.platformio\packages\tool-openocd\openocd\scripts"
& $ocd -s $scripts -f interface/stlink.cfg -c "transport select swd" -f target/stm32f1x.cfg `
  -c "reset_config none" `
  -c "program `"$bak`" 0x08000000 verify reset exit"
```

实测输出（关键行）：

```text
Info : device id = 0x00006410
Info : flash size = 64 KiB
** Programming Started **
** Programming Finished **
** Verify Started **
** Verified OK **
** Resetting Target **
```

校验：恢复后用 pyOCD 回读 64KB，SHA256 与备份**完全一致**（`9CA0BBC9…3650`）。验证完又把 `examples\stm32-blink` 烧了回去；所以**当前芯片是 blink 固件，不是这个 Keil 演示**。

- **不要**用 `.\mcu.cmd flash -Target stm32 -Method pyocd -Firmware <64KB.bin>` 恢复：实测会失败并留下写坏的扇区（见 §7）。
- 恢复演示固件后板子会运行 Keil 的 USB MSD 演示；想回到 blink，再执行一次 `.\mcu.cmd flash -Target stm32`。

## 10. 安全边界

- 不要 mass erase / chip erase；不要把 option bytes、读保护（RDP）当排错手段。只有在明确要清空整片且已备份时才考虑擦除。
- 本流程结束时只读检查：`0x1FFFF800` = `0xFFFF5AA5`（RDP=`0xA5`，未开读保护）、`0x1FFFF804`–`0x1FFFF80C` = `0xFFFFFFFF`。没有写过它们。
- `BOOT0=0` 才从主 Flash 启动；`BOOT0=1` 是系统 bootloader，不是“正常运行”模式。
- 覆盖前先备份；本 kit 的备份在 `backups\`。`clean` 只删构建产物，不擦芯片。
- 不要用 `pip install` 去改全局 prettytable/pyOCD 版本解决兼容问题；用 shim。本次操作没有修改全局 Python 包。

## 11. 常见坑速查

| 现象 | 原因 / 解决 |
|---|---|
| `Invalid value for hrules. Must be HRuleStyle.` | pyOCD 0.47.0 + prettytable 3.19.0 不兼容。用 `mcu.cmd` 或 `python tools\pyocd_shim.py ...`，不要直接 `pyocd` / `python -m pyocd`。 |
| `PermissionError ... .platformio\platforms.lock` | `~\.platformio` 只读（沙箱/权限）。`mcu.cmd` 会自动启用 `tools\pio_sandbox`（会打印 NOTE）：缓存重定向到 kit 内的 `.pio-state`，复用 `~\.platformio` 的 core/penv/平台/包，并屏蔽包锁文件；普通终端无此问题。直接跑 `python -m platformio` 时拿不到这层回退，需用 `mcu.cmd` 或设置等价环境。 |
| `libusb_open() failed with LIBUSB_ERROR_ACCESS` | ST-Link 刚被 pyOCD 释放/被别的进程占用。等 1–2 秒重试；关掉其它 OpenOCD/pyOCD/STM32CubeProgrammer/Keil；用 `python tools\pyocd_shim.py list` 确认探针还在。 |
| `pyocd commander` 里 `savemem`/`program` 文件路径不对 | commander 把反斜杠当转义符。**路径用正斜杠**：`mcu-terminal/backups/x.bin`。 |
| 读寄存器两次一样、程序好像停了 | 内核 Halted（可能被上一次 pyOCD flash 或调试连接停住）。`-M attach` 不会恢复它；加 `-c "go"`，或 `python tools\pyocd_shim.py reset -t stm32f103rc`；用 `-c "st"` 确认 `Running`。不要依赖默认连接模式。 |
| 两次 ODR 读数相同 | 采样相位可能碰巧相同。多采几次（≥4，推荐 6–7 次）或 500 ms 间隔，看到 `0x2000`/`0x0000` 交替。 |
| `Core is not halted; cannot read core registers` | 内核正在运行，`reg pc` 需要在暂停时读。用 `st` 看状态，或临时 `-M halt`（读后记得 `go`）。取证只需读内存，不用读 PC。 |
| `identical ... programmed 0 bytes` 但退出码 0 | pyOCD 发现内容已相同而跳过；没写入。强制重写用 `-Method pio`。 |
| pyOCD 写 64KB 备份失败 `flash program page failure ... 0x08000000` | 目标页大小不匹配（256KB/2KB vs 64KB/1KB）。整片恢复用 OpenOCD/CLI，不要用 pyOCD。 |
| OpenOCD `Warn : Adding extra erase range` | 1KB 页对齐的正常提示；看 `Verified OK` / `SUCCESS`。 |
| PowerShell 里一堆红色 `NativeCommandError` 但最后 `SUCCESS` | OpenOCD/pyOCD 把进度写到 stderr，PowerShell 5 把它显示成错误；看退出码和 `** Verified OK **` / `[SUCCESS]`。 |
| LED 不亮但 ODR 在翻转 | 板型/LED 引脚未确认；PC13 是常见 Blue Pill 接法，不保证实物如此。核对原理图、LED 有效电平；换引脚改 `LED_PIN`。 |
| `monitor` 打不开 / 没有 COM | ST-Link V2 无 VCP；本机当前 USB-UART（COM7）接的是 ESP32，STM32 需要外接 3.3V USB-UART 接 PA9/PA10，见 §8。 |
| `-Port` 指向蓝牙口 | 选 `detect` 中的 USB-UART 口，不要用蓝牙 COM3–COM6。 |
| 改板上电后不运行 | 检查 `BOOT0=0`、是否真的烧录成功（§6）、是否 `-Method pyocd` 跳过了写入（§7）。 |

## 12. 最短复现清单

```powershell
# 在 mcu-terminal 根目录
.\mcu.cmd doctor
.\mcu.cmd build -Target stm32
.\mcu.cmd flash -Target stm32
# 证明在跑：多采几次 GPIOC->ODR 的 bit13，应看到 0x2000 / 0x0000 交替
python tools\pyocd_shim.py commander -t stm32f103rc -M attach -c "go" `
  -c "sleep 600" -c "read32 0x4001100C" -c "sleep 600" -c "read32 0x4001100C" `
  -c "sleep 600" -c "read32 0x4001100C" -c "sleep 600" -c "read32 0x4001100C"
```

实测耗时参考：build 约 4.2 s（首次）/ 1.0 s（增量），flash 约 1.9 s，OpenOCD 整片恢复约 3.6 s，内核查证会话（6×600 ms 采样）约 5 s。

## 13. `mcu.ps1` 对 STM32 的等价实现（便于排错）

| kit 命令 | 实际执行 |
|---|---|
| `build -Target stm32` | `python -m platformio run -d examples\stm32-blink` |
| `flash -Target stm32` | `python -m platformio run -d examples\stm32-blink -t upload`（`upload_protocol=stlink` → OpenOCD） |
| `flash -Target stm32 -Method pyocd` | `python tools\pyocd_shim.py flash -W -t stm32f103rc <firmware.elf>`（小 ELF 备用；CLI 烧完会尝试 reset 让内核继续跑） |
| `flash -Target stm32 -Firmware <file>` | 默认 `-Method openocd`：`openocd ... -c "program <file> [addr] verify reset exit"`；`.bin` 默认 `0x08000000` |
| `monitor -Target stm32 -Port COMx` | `python -m platformio device monitor -d examples\stm32-blink -b 115200 -p COMx` |
| `clean -Target stm32` | `python -m platformio run -d examples\stm32-blink -t clean`（只清构建产物） |
| `detect` / `doctor` | 列串口 + `pyocd_shim.py list`；检查工具/示例/探针 |

`~\.platformio` 不可写时，`mcu.cmd` 会设置 `PYTHONPATH=<kit>\tools\pio_sandbox`，把可写缓存重定向到 `<kit>\.pio-state`，复用 `~\.platformio` 的 core（含 ESP-IDF venv）/平台/包并屏蔽包锁文件；这只在受限环境中生效，普通终端不会启用。

---

相关文档：[`route.md`](route.md)（学习路线）· [`troubleshooting.md`](troubleshooting.md)（报错速查）· [`backups\README.md`](../backups/README.md)（备份详情）
