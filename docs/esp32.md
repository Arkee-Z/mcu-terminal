# ESP32 纯终端路线（Windows + PlatformIO + esptool）

目标：不装 VS Code / Arduino IDE，只在终端里完成 ESP32 的 **编辑 → 构建 → 烧录 → 串口监视**。
示例：`examples/esp32-blink/`（经典 ESP32 DevKit / `esp32dev`，板载 LED 多数在 GPIO2，串口 115200 8N1）。

> **验证状态（2026-12-21 更新）**
> - **硬件已连接并完成实测**：`COM7`（CP210x `10C4:EA60`），`ESP32-D0WD-V3` rev3.1，MAC `f4:2d:c9:71:3b:68`。ESP-IDF 构建、PlatformIO 上传、esptool 合并镜像直刷、串口输出和交互式 monitor 均已验证；记录见 [evidence/esp32-normal-terminal-verification.md](evidence/esp32-normal-terminal-verification.md)。
> - **Arduino env 已验证（2026-12-21）**：`esp32dev-arduino` 的构建（34.11 s）、PlatformIO 上传（12.46 s）、串口、交互式 monitor、Arduino 合并镜像（含 `boot_app0.bin`）的 esptool 直刷均通过；完整记录见 [evidence/esp32-arduino-verification.md](evidence/esp32-arduino-verification.md)。
> - **ESP-IDF 必须在普通 PowerShell（DSH 沙箱之外）中构建**：DSH workspace-write 沙箱会卡住 CMake/Ninja（见 §9.2）；Arduino env 用 SCons，本次在当前终端内构建成功（框架已装）。ESP-IDF 在普通 PowerShell 中已构建并烧录成功。
> - **ESP-IDF 工程必须在纯 ASCII 路径构建**：本 kit 位于含中文的路径，CMake 会生成 GBK 编码的 `build.ninja`，PlatformIO 按严格 UTF-8 读取会报 `UnicodeDecodeError: ... 0xce ...`。本次验证使用 `C:\mcu\esp32-blink`（从 `examples\esp32-blink` 复制）；`mcu.ps1` 现在会快速拦截非 ASCII 的 ESP-IDF 工程路径并给出复制命令，详见 §9.1。Arduino env 不走 CMake，不受此路径问题影响。
> - **macOS 跨平台实测（2026-12-22，Apple Silicon）**：`/dev/cu.usbserial-0001`（CP2102 `10C4:EA60`）；`./mcu.sh` 的 ESP-IDF 首次构建 169.80 s、PlatformIO 上传 57.14 s；Arduino 构建 5.18 s、上传 6.10 s；两个 env 的串口输出/monitor 与 `merged-idf.bin` / `merged-arduino.bin` 的 esptool 直刷均通过。记录见 [evidence/macos-esp32-verification.md](evidence/macos-esp32-verification.md)。

## 1. 环境与版本（本机实测）

| 组件 | 版本/位置 |
| --- | --- |
| Python | 3.15.2（`python` 可用） |
| PlatformIO Core | 6.2.0，**没有 `pio` 命令**，统一用 `python -m platformio` |
| espressif32 平台 | 9.0.0（`~/.platformio/platforms/espressif32`） |
| framework-espidf | 4.60101.0（即 ESP-IDF 6.1.1），已安装 |
| 工具链 | `toolchain-xtensa-esp-elf` 15.2.0+20251204、`tool-cmake` 3.30.2、`tool-ninja` 1.9.0、`tool-esptool` 2.50400.0（esptool 5.4.0，PlatformIO 上传用） |
| esptool（直接烧录用） | **5.7.0**，全局模块：`python -m esptool version` |
| Arduino 框架 | 已安装并验证：`framework-arduinoespressif32` **4.40000.0** + `framework-arduinoespressif32-esp32-libs` **4.0.0**；Arduino env 实际使用 `toolchain-xtensa-esp-elf` 15.2.0。PlatformIO 平台还声明了 Arduino 非可选的 `toolchain-riscv32-esp`（约 933MB），但 `esp32dev` 不需要；本机验证时跳过，详见 §2 和 [evidence/esp32-arduino-verification.md](evidence/esp32-arduino-verification.md) |
| 当前 ESP32 硬件 | `COM7`（Silicon Labs CP210x，`10C4:EA60`）；`ESP32-D0WD-V3` rev3.1，40MHz 晶振，MAC `f4:2d:c9:71:3b:68`，4MB Flash |

检查命令（在 `mcu-terminal` 目录下）：

```powershell
python --version
python -m platformio --version
python -m esptool version
.\mcu.cmd doctor
.\mcu.cmd detect
```

## 2. 两个环境：默认 ESP-IDF，可选 Arduino

`examples/esp32-blink/platformio.ini` 定义了两个互不冲突的环境（源码按环境选择）：

| 环境 | 框架 | 源文件 | 说明 |
| --- | --- | --- | --- |
| `esp32dev`（**默认**） | `espidf` | `src/idf_main.c`（`app_main` + FreeRTOS + `driver/gpio.h`） | 本机已装好，离线可构建；首次编译较慢 |
| `esp32dev-arduino`（可选） | `arduino` | `src/arduino_main.cpp`（`setup/loop`、`Serial`、`digitalWrite`） | 初学者更直观；**已安装框架并验证**（2026-12-21）；用 SCons，不受 ESP-IDF 的 CMake/中文路径问题影响 |

为什么默认选 ESP-IDF：`framework-espidf` 6.1.1、xtensa 工具链、CMake/Ninja 都已就绪，**默认环境不需要联网**；Arduino env 也能用（2026-12-21 验证），本机已装框架包 `framework-arduinoespressif32` 4.40000.0 + `...-esp32-libs` 4.0.0。

> **Arduino 首次安装说明**：PlatformIO 平台 `espressif32@9.0.0` 除了框架包，还把 `toolchain-riscv32-esp` 声明为 Arduino 非可选包（Windows 包约 933 MB；平台元数据按 890 MB 估算），但 `esp32dev` 是 Xtensa，不使用 RISC-V 工具链。本机在慢速 GitHub 链路上下载该包长时间卡住，为完成验证改为安装框架包（tarball 的 SHA256 与 PlatformIO registry 一致），并临时在平台 `platform.py` 中为 Arduino+`esp32` 跳过 `toolchain-riscv32-esp`；因此本机 `pkg list` 中没有这个 RISC-V 工具链。Arduino 构建实际使用已安装的 `toolchain-xtensa-esp-elf`。重装/升级平台或换机器时，需要重新处理这一平台问题（或等 933 MB 包下载完成），详见 [evidence/esp32-arduino-verification.md](evidence/esp32-arduino-verification.md) §4。

ESP-IDF 环境由 `CMakeLists.txt` + `src/CMakeLists.txt` 只注册 `idf_main.c`；Arduino 环境用 `build_src_filter = +<arduino_main.cpp>` 只编译 Arduino 源文件。ESP-IDF 环境不要再加 `build_src_filter`（会警告并被忽略）。

## 3. 构建

ESP-IDF 构建在**普通 PowerShell 窗口**（不要在 DSH 沙箱内）执行；由于 kit 路径含中文，ESP-IDF 必须使用纯 ASCII 的工程副本，`mcu.ps1` 会对非 ASCII 的 ESP-IDF 路径快速报错。Arduino env 用 SCons，不使用 CMake/Ninja；本机框架已装，2026-12-21 已在当前终端内构建成功（本页命令仍统一用 ASCII 副本 `C:\mcu\esp32-blink`）。

```powershell
# 1) 复制到 ASCII 路径（只需一次；改源码后重新复制或用 robocopy 同步）
Copy-Item -Recurse examples\esp32-blink C:\mcu\esp32-blink

# 2) 构建默认 env esp32dev（ESP-IDF）
.\mcu.cmd build -Target esp32 -Project C:\mcu\esp32-blink

# Arduino 环境（已装框架并验证；SCons，不需要 CMake/普通 PowerShell）
.\mcu.cmd build -Target esp32 -Project C:\mcu\esp32-blink -Env esp32dev-arduino

# 不用 mcu.cmd 的等价原生命令
python -m platformio run -d C:\mcu\esp32-blink
python -m platformio run -d C:\mcu\esp32-blink -e esp32dev-arduino
```

实测（普通 PowerShell，2026-12-20）：

- 全新副本首次构建：`BUILD_EXIT=0`，墙钟 **141 s**；增量构建 `[SUCCESS] Took 4.41 seconds`。
- 产物在 `C:\mcu\esp32-blink\.pio\build\esp32dev\`：

  | 文件 | 大小 | 写入地址（合并镜像用） |
  | --- | --- | --- |
  | `bootloader.bin` | 25904 B | 0x1000 |
  | `partitions.bin` | 3072 B | 0x8000 |
  | `firmware.bin` | 147952 B（SHA256 `78E2FE5E…F28302`） | 0x10000 |
  | `firmware.elf` | 3022172 B | — |

- PlatformIO 的 RAM/Flash 占用数字本次未单独保存（构建输出在普通窗口内；摘要见 [evidence/esp32-normal-build-summary.txt](evidence/esp32-normal-build-summary.txt)、完整记录见 [evidence/esp32-normal-terminal-verification.md](evidence/esp32-normal-terminal-verification.md)）。
- 首次构建约 2–3 分钟：包括 CMake 配置和 ESP-IDF 组件编译；之后增量构建几秒。工程根目录还会生成 `sdkconfig.esp32dev`。
- **Arduino env 实测（2026-12-21，当前终端内 SCons 构建）**：`BUILD_EXIT=0`，PlatformIO 计时 **34.11 s**；`RAM 23208 / 327680 B (7.1%)`、`Flash 287613 / 1310720 B (21.9%)`。产物在 `C:\mcu\esp32-blink\.pio\build\esp32dev-arduino\`：`bootloader.bin` 23584 B、`partitions.bin` 3072 B、`firmware.bin` 291584 B、`firmware.elf` 6106716 B。其分区表含 OTA 数据区，合并镜像需要 `boot_app0.bin`（已实测，见 §4.3 和 [evidence/esp32-arduino-verification.md](evidence/esp32-arduino-verification.md)）。

清理：

```powershell
.\mcu.cmd clean -Target esp32 -Project C:\mcu\esp32-blink                       # 清理默认 env
.\mcu.cmd clean -Target esp32 -Project C:\mcu\esp32-blink -Env esp32dev-arduino # 清理 Arduino env
# 彻底清理（两个 env 一起）：
Remove-Item C:\mcu\esp32-blink\.pio\build -Recurse -Force
```

## 4. 烧录

### 4.1 PlatformIO 上传（推荐，自动处理地址与复位）

```powershell
# 关闭占用串口的监视器/串口助手，然后（普通 PowerShell）：
.\mcu.cmd flash -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink
.\mcu.cmd flash -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink -Env esp32dev-arduino  # 已验证

# 等价原生命令
python -m platformio run -d C:\mcu\esp32-blink -t upload --upload-port COM7
python -m platformio run -d C:\mcu\esp32-blink -e esp32dev-arduino -t upload --upload-port COM7
```

- 上传端口形如 `COM7`；`platformio.ini` 里 `upload_speed = 921600`。
- 实测（2026-12-20，本机 COM7/ESP32-D0WD-V3）：`.\mcu.cmd flash -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink` 退出码 0，自动进入下载模式并上传成功（本次耗时 170.8 s，包含 PlatformIO 的构建/上传流程；随后串口输出见 §5）。烧录后无需手动按 BOOT/EN。
- **Arduino env 实测（2026-12-21）**：`flash -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink -Env esp32dev-arduino` 退出码 0，**12.46 s**；自动写入 `bootloader.bin@0x1000`、`partitions.bin@0x8000`、`boot_app0.bin@0xe000`、`firmware.bin@0x10000`，`Hash of data verified`，无需手动 BOOT/EN；随后串口输出见 §5。日志：[evidence/esp32-arduino-flash.log](evidence/esp32-arduino-flash.log)。
- 想要更快的纯烧录，可用 §4.2 的合并镜像直刷（本次 9 s）。
- 若校验/写入不稳定，把 `upload_speed` 改成 `460800`（`esp32dev` 板定义默认值）或 `115200` 再试。
- 不写 `-Port` 时 PlatformIO 会尝试自动探测，但本机有蓝牙串口等干扰，**建议始终显式 `-Port`**。

### 4.2 esptool 直接烧录（合并镜像，地址 0x0）

esptool 5.7.0 的命令是 **连字符** 形式：`write-flash`、`merge-bin`。旧的下划线写法 `write_flash` / `merge_bin` 仍可用，但会打印 `WARNING: Deprecated`；`mcu.ps1` 的 esptool 分支已使用 `write-flash`，本文命令统一用连字符形式。

先生成合并镜像（在 ASCII 构建副本 `C:\mcu\esp32-blink` 下执行；用默认 ESP-IDF 环境的产物）：

```powershell
cd C:\mcu\esp32-blink

python -m esptool --chip esp32 merge-bin -o merged-idf.bin `
  --flash-mode dio --flash-freq 40m --flash-size 4MB `
  0x1000 .pio\build\esp32dev\bootloader.bin `
  0x8000 .pio\build\esp32dev\partitions.bin `
  0x10000 .pio\build\esp32dev\firmware.bin
```

实测：`MERGE_EXIT=0`，0.2 s；`merged-idf.bin` = **213488 B**，SHA256 `2D51C2AB…43C5E3`。同一文件已放在 `examples\esp32-blink\merged-idf.bin` 和 `docs/evidence/esp32-merged-idf.bin`。`--flash-mode/--flash-freq/--flash-size` 会写进 bootloader 头，之后按 0x0 整包写入即可：

```powershell
# 合并镜像从 0x0 开始写
python -m esptool --chip esp32 --port COM7 --baud 921600 write-flash 0x0 merged-idf.bin
```

也可以不合并、按偏移分写（与 PlatformIO 上传等价的内容）：

```powershell
python -m esptool --chip esp32 --port COM7 --baud 921600 write-flash `
  --flash-mode dio --flash-freq 40m --flash-size 4MB `
  0x1000 .pio\build\esp32dev\bootloader.bin `
  0x8000 .pio\build\esp32dev\partitions.bin `
  0x10000 .pio\build\esp32dev\firmware.bin
```

用 `mcu.cmd` 直接烧合并镜像（`-Method esptool`，地址默认 0x0）：

```powershell
.\mcu.cmd flash -Target esp32 -Port COM7 -Method esptool -Firmware C:\mcu\esp32-blink\merged-idf.bin -Address 0x0
```

实测：`FLASH_ESPTOOL_EXIT=0`，**9 s**；烧录后串口输出正常（banner + `LED ON`/`LED OFF`，见 [evidence/esp32-serial-esptool.log](evidence/esp32-serial-esptool.log)）。

注意：
- 上面 ESP-IDF 的偏移来自本机实际安装的 `builder/frameworks/espidf.py`、`esp32dev.json` 和默认分区表；**已用这些偏移生成 213488 B 合并镜像并在本机 ESP32-D0WD-V3 上实刷验证**（串口输出正常）。若你改过分区表、启用 Secure Boot/OTA、或用别的板子/Arduino env，偏移会变，请以构建日志/`partitions.bin` 为准。
- 0x0 只适用于 **合并镜像**；把单独的 `firmware.bin` 写到 0x0 不会正常启动（app 应在 0x10000）。
- `-Firmware` 若给的是 Arduino 环境的单 app `firmware.bin`，不能只写 0x10000 就启动；需要额外的 bootloader/partitions/`boot_app0.bin`。请按 §4.3 生成并烧录合并镜像（已验证），或直接用 PlatformIO upload。
- 更多用法：`python -m esptool write-flash -h`、`python -m esptool merge-bin -h`。

### 4.3 Arduino 环境的合并镜像（已在本机验证）

Arduino 环境除 app 外还需要 `boot_app0.bin`。本机实测的偏移与 PlatformIO 上传日志一致：
`.pio\build\esp32dev-arduino\bootloader.bin` → 0x1000，`partitions.bin` → 0x8000，`firmware.bin` → 0x10000；框架包的 `boot_app0.bin`（`framework-arduinoespressif32\tools\partitions\boot_app0.bin`）→ 0xe000。

```powershell
# 在 C:\mcu\esp32-blink 下执行
python -m esptool --chip esp32 merge-bin -o merged-arduino.bin `
  --flash-mode dio --flash-freq 40m --flash-size 4MB `
  0x1000 .pio\build\esp32dev-arduino\bootloader.bin `
  0x8000 .pio\build\esp32dev-arduino\partitions.bin `
  0xe000 "$env:USERPROFILE\.platformio\packages\framework-arduinoespressif32\tools\partitions\boot_app0.bin" `
  0x10000 .pio\build\esp32dev-arduino\firmware.bin
```

实测（2026-12-21，esptool 5.7.0）：`MERGE_EXIT=0`；`merged-arduino.bin` = **357120 B**，SHA256 `BDEEDB67B28916C016E5A60F4FF9128AEBD5EE969BB8A3CCAD008CF1C861ECE2`；镜像副本在 `examples\esp32-blink\merged-arduino.bin` 和 `docs\evidence\esp32-arduino-merged.bin`。

直刷（合并镜像从 0x0 开始）：

```powershell
.\mcu.cmd flash -Target esp32 -Port COM7 -Method esptool -Firmware C:\mcu\esp32-blink\merged-arduino.bin -Address 0x0
```

实测：退出码 0，3.7 s，`Hash of data verified`；随后串口输出 Arduino banner + `LED ON`/`LED OFF`（各 4 次）。日志：[evidence/esp32-arduino-esptool-flash.log](evidence/esp32-arduino-esptool-flash.log)、[evidence/esp32-arduino-esptool-serial.log](evidence/esp32-arduino-esptool-serial.log)。

## 5. 串口监视

```powershell
# 在普通 PowerShell 窗口、先关掉其他占用 COM7 的程序（包括上一次 monitor）
.\mcu.cmd monitor -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink -Baud 115200
# 等价：
python -m platformio device monitor -d C:\mcu\esp32-blink -p COM7 -b 115200
```

- 实测（2026-12-20）：交互式运行 `.\mcu.cmd monitor -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink` 成功打开 `COM7 | 115200 8-N-1`，输出完整 ESP-IDF 启动日志（bootloader、分区表、芯片 rev v3.1、4MB Flash、`ESP-IDF blink...`、`target=esp32, cores=2`）以及连续的 `LED ON`/`LED OFF`；`Ctrl+C` 正常退出。
- **Arduino env 实测（2026-12-21）**：`monitor -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink -Env esp32dev-arduino -Baud 115200` 输出 ESP32 启动日志、`ESP32 Arduino blink: LED on GPIO2, serial 115200 8N1` 和连续 `LED ON`/`LED OFF`，`Ctrl+C` 可退出。串口抓取见 [evidence/esp32-arduino-serial.log](evidence/esp32-arduino-serial.log)（PlatformIO 上传后）、[evidence/esp32-arduino-esptool-serial.log](evidence/esp32-arduino-esptool-serial.log)（合并镜像直刷后）。
- **monitor 需要交互式终端**：PlatformIO 的 `pio device monitor` 在管道/重定向 stdin 的环境里会报 `requires an interactive terminal on stdin`（我们后台自动化测试时遇到）；请在普通 PowerShell 窗口里运行。
- 波特率 **115200 8N1**，必须与代码一致（ESP-IDF 默认 console 和 Arduino `Serial.begin(115200)` 都是 115200）。
- 启动后实测看到（ESP-IDF 环境）：

  ```text
  ESP-IDF blink: LED on GPIO2, serial 115200 8N1
  target=esp32, cores=2
  LED ON
  LED OFF
  ...
  ```

  Arduino 环境实测首行是 `ESP32 Arduino blink: LED on GPIO2, serial 115200 8N1`，随后 `LED ON` / `LED OFF` 每 500 ms 交替：

  ```text
  ESP32 Arduino blink: LED on GPIO2, serial 115200 8N1
  LED ON
  LED OFF
  ...
  ```
- 打开 monitor 时板子会复位，能看到完整 boot 日志；如果打开较晚错过了最早几行，按一下 EN/RST 可重看。
- 退出监视：`Ctrl+C`。**上传前必须先退出 monitor**，否则串口被占用。

## 6. BOOT / EN 下载模式

- **EN**（有的板标 `RST`）：复位。**BOOT**（有的板标 `FLASH`/`IO0`）：下载模式选择，低电平进入串口下载。
- 大多数 DevKit 的 USB-UART 桥（CP2102/CH340）已把 DTR/RTS 接到 EN/IO0，esptool/PlatformIO 会自动复位进下载模式，通常无需按键。**本机实测**：`.\mcu.cmd flash -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink` 与 esptool 合并镜像直刷都自动完成下载+复位，没有手动按 BOOT/EN。
- 自动下载失败时手动进入：**按住 BOOT → 短按一下 EN → 松开 BOOT**；此时再执行 `flash` 命令。烧录完成后短按 EN 让程序运行。
- `Failed to connect to ESP32`、`Connecting........_____` 反复出现时，先确认端口正确、驱动正常、串口未被占用，再试手动 BOOT/EN 和降低波特率（`--baud 115200` 或 `upload_speed = 460800`）。
- 正常运行时不要把 GPIO0 拉低；GPIO2 是启动 strapping 引脚之一，但本示例只把它当 LED 输出。避免在 GPIO0/GPIO2/GPIO12/GPIO15 上接会拉低电平的外部电路。

## 7. USB-UART 驱动（CP2102 / CH340）

| 桥接芯片 | 常见 VID:PID | 驱动 |
| --- | --- | --- |
| CP2102 / CP210x | `10C4:EA60` | Silicon Labs CP210x USB to UART Bridge VCP Driver（Windows 10/11 常可经 Windows Update 自动装） |
| CH340 / CH341 | `1A86:7523` | WCH CH341SER 驱动（老系统可能需手动装，wch-ic.com） |
| ESP32-S3/C3 原生 USB（非本示例） | `303A:xxxx` | 通常系统自带 CDC；本示例针对带 USB-UART 桥的经典 ESP32 DevKit |

- 插板后看设备管理器 `端口 (COM 和 LPT)`；没有 COM 口、或设备带黄色感叹号 → 装/重装对应驱动。
- 本机实测：ESP32 的 CP210x 已正常枚举为 **COM7**（`USB VID:PID=10C4:EA60`，Silicon Labs CP210x USB to UART Bridge），`.\mcu.cmd detect` 显示该端口，`esptool chip-id`、PlatformIO 上传、esptool 直刷、monitor 均能打开它；驱动安装/识别已验证。其他机器若无 COM 口，按上表装驱动。
- 蓝牙串口（`BTHENUM`）不是 ESP32；上传/monitor 时务必选 USB-UART 对应的 COM 口。
- 部分板子是"USB-C 直连 + CH340/CP2102"或双口，认准 USB-UART 那个口（另一个可能是原生 USB JTAG）。

## 8. 示例文件

```text
examples/esp32-blink/
  platformio.ini          # 两个 env；default_envs = esp32dev
  CMakeLists.txt          # ESP-IDF 工程入口（Arduino env 忽略）
  src/
    CMakeLists.txt        # ESP-IDF 只注册 idf_main.c
    idf_main.c            # 默认 env：GPIO2 闪烁 + printf
    arduino_main.cpp      # 可选 env：GPIO2 闪烁 + Serial.println
  README.md
  merged-idf.bin          # ESP-IDF env 合并镜像（213488 B）；重新构建后应重新生成
  merged-arduino.bin      # Arduino env 合并镜像（357120 B，含 boot_app0.bin）；已验证
```

- 实测的构建副本在 `C:\mcu\esp32-blink`（ASCII 路径；`examples\esp32-blink` 的完整拷贝）。在 kit 中文路径直接构建会被 `mcu.ps1` 快速拦截；使用 `-Project C:\mcu\esp32-blink` 构建/烧录/monitor。
- LED 在 **GPIO2**（多数 ESP32 DevKit 板载 LED，高电平点亮；部分克隆板低电平点亮或引脚不同）。串口 `LED ON/LED OFF` 是不依赖 LED 极性的检查；本次已验证串口输出，实物 LED 是否在 GPIO2 未用肉眼确认。
- 串口是 **UART0**（经 USB-UART 桥），不是 USB-CDC。
- 串口输出用 `\n` 结尾（ESP-IDF stdout 行缓冲）；不需要额外 `fflush`。

## 9. 故障排查

### 9.1 UnicodeDecodeError 0xce 读取 build.ninja

**当前 `mcu.ps1` 的行为**：当目标是 `esp32`、env 是 ESP-IDF、工程路径含非 ASCII 字符时，`build` / `flash` 会在启动 PlatformIO 前直接报错并给出复制到 `C:\mcu\<工程名>` 的命令（退出码 1）。因此 kit 中文路径下不会再花时间编译到后期才因编码失败；按报错里的命令用 `-Project` 构建即可。

**现象**（历史）：ESP-IDF 构建在 CMake 配置后报

```text
UnicodeDecodeError: 'utf-8' codec can't decode byte 0xce in position ...: invalid continuation byte
```

**根因（本次已用字节级证据确认）**：本机系统 ANSI 代码页是 CP936/GBK。CMake 的 Ninja 生成器把 build.ninja 中含中文的路径按 GBK 写入，而文件不是合法 UTF-8。本工程路径中的“文档”在 GBK 里是 `CE C4 B5 B5`，`0xce` 正是“文”的首字节。PlatformIO 的 `espressif32` 9.0.0 ESP-IDF builder 在 `extract_linker_script_fragments()` 中以 `encoding="utf8"` 严格读取 `.pio\build\<env>\build.ninja`（`builder/frameworks/espidf.py:615`），路径含中文时就会炸。证据：`docs/evidence/esp32-trycompile-build.ninja`（CMake 编译器探测阶段生成，5887 字节），`docs/evidence/esp32-check-build-ninja.py` 报告：

```text
valid_utf8: NO -> 'utf-8' codec can't decode byte 0xce in position 1237: invalid continuation byte
non-ascii bytes: ['0xb5', '0xc4', '0xce']
line 36 : cmake_ninja_workdir = C$:/Users/Administrator/OneDrive/ÎÄµµ/.../examples/esp32-blink/.pio/build/...
```

**可靠修复：把工程放到纯 ASCII 路径下构建**（同时避开 OneDrive 同步/中文路径带来的其它编码与锁问题；**2026-12-20 已实测成功**）：

```powershell
# 例：复制到 ASCII 路径后构建（复制时连同 platformio.ini、CMakeLists.txt、src 一起）
Copy-Item -Recurse examples\esp32-blink C:\mcu\esp32-blink
cd C:\mcu\esp32-blink
Remove-Item .pio -Recurse -Force -ErrorAction SilentlyContinue
python -m platformio run
```

然后可在 ASCII 路径下用 `mcu.cmd -Project C:\mcu\esp32-blink ...` 或直接 `python -m platformio` 烧录/监视。实测：全新构建 141 s、增量 4.41 s，烧录/串口/monitor 全部成功（[evidence/esp32-normal-terminal-verification.md](evidence/esp32-normal-terminal-verification.md)）。

为什么其它做法不可靠：
- **重跑一次就好**：不可靠。本次没复现“失败后重跑成功”，但编码取决于 CMake 写文件时的 ANSI 代码页和路径，路径不变时重新生成 build.ninja 仍是同样的 GBK 字节；只有 CMake 没重新生成/环境变化时才可能“碰巧成功”。
- **删除 `.pio\build` 重新生成**：不改变 CMake 的输出编码，仍会写入 GBK 路径；**不是可靠修复**。
- **源文件/ini 存成 UTF-8**：这是好习惯（本示例都是 UTF-8 无 BOM），但 build.ninja 的编码由 CMake 决定，存 UTF-8 不能修复该问题。
- `chcp 65001`、`PYTHONUTF8=1` 只影响控制台/Python，不能保证 CMake 用 UTF-8 写 build.ninja，不要依赖。
- 把整个工程搬到 ASCII 路径是唯一在本机被字节证据支持的办法。若不想搬家，可只把构建副本放 ASCII 路径（源码仍可维护在仓库里），在副本里构建/烧录。

### 9.2 DSH 沙箱内构建立即卡在 “Reading CMake configuration...”

在 DSH 的 workspace-write 沙箱里（或任何与它等价的受限环境里）如果直接运行 PlatformIO 做 ESP-IDF 构建，会停在：

```text
Reading CMake configuration...
```

然后一直不结束。**当前的 `mcu.ps1` 会提前拦截这种情况**（见下方处理），不会再真的卡住。原因不是工程配置，而是 **沙箱里 CMake 的编译器探测（try_compile）所调用的 Ninja 无法正常完成子进程**：

- 进程树是 `python -> SCons -> cmake -> ninja -v cmTC_xxxx`；ninja 空闲且没有 `cmd.exe`/`gcc` 子进程。Ninja 编译规则（直接启动 gcc）能生成 `.obj`，但 CMake 的链接规则用 `cmd.exe /C ...`，这一步卡住。
- 用**纯 ASCII 临时目录**里的最小 CMake 工程（`cmake -G Ninja`，只 `project(mini C)`）也能复现（停在 `Detecting C compiler ABI info`），所以与中文路径、OneDrive、锁文件、espidf 都无关。
- 同样的 CMake/Ninja 构建在**普通 PowerShell（沙箱外）已验证可正常完成**：2026-12-20 用 ASCII 工程副本 `C:\mcu\esp32-blink` 全新构建 141 s 并完成烧录/串口验证（[evidence/esp32-normal-terminal-verification.md](evidence/esp32-normal-terminal-verification.md)）。

处理：
1. 在**普通 PowerShell 窗口**（不是 DSH 会话）里运行构建；`mcu.cmd` 会自动检测 `~/.platformio` 不可写并启用 `tools\pio_sandbox` 兼容层，但那只能绕过锁文件，**绕过不了 Ninja 卡死**。
2. 在沙箱里建议只做 `doctor` / `detect` / 编辑 / 阅读（ESP-IDF 构建）。`mcu.ps1` 已对“沙箱内、目标为 ESP-IDF env”的构建做保护：`.\mcu.cmd build -Target esp32` 会在启动 PlatformIO 前直接报错并提示换到沙箱外；确实想试可加 `-AllowSandbox`（预期仍会卡在 `Reading CMake configuration...`）。`-Env esp32dev-arduino` 不受此保护；本机框架已装，2026-12-21 已在当前终端内用 SCons 构建/烧录/监视成功。首次安装框架包或下载平台包仍需要网络，若网络受限请在普通终端安装。
3. 不要把“卡住”当成代码错误去反复删 `.pio`；`Ctrl+C` 结束，换到沙箱外重试。
4. 本会话的关键复现材料保存在 `docs/evidence/`（`esp32-minimal-cmake-ninja-repro.py`、`esp32-session-evidence.md`、`esp32-trycompile-build.ninja`、`esp32-build-ninja-encoding.txt`、`esp32-sandbox-guard.log` 等）；会话临时目录 `.tmp-work/` 不属于交付物。

### 9.3 其它常见问题

| 现象 | 可能原因 | 处理 |
| --- | --- | --- |
| `pio` 不是内部或外部命令 | 本机没有 `pio` 在 PATH | 用 `python -m platformio ...`，或 `.\mcu.cmd` |
| `ERROR: ESP-IDF build path contains non-ASCII characters` | kit 位于含中文的路径；CMake 写 GBK `build.ninja`，PlatformIO 严格按 UTF-8 读取 | 复制到纯 ASCII 路径：`Copy-Item -Recurse examples\esp32-blink C:\mcu\esp32-blink`，然后加 `-Project C:\mcu\esp32-blink`（见 §9.1） |
| `pio device monitor` 报 `requires an interactive terminal on stdin` | stdin 是管道/重定向（后台任务、自动化） | 在普通 PowerShell 窗口交互式运行 monitor；脚本里请用 pyserial 直接读串口 |
| 构建报缺少 `framework-arduinoespressif32` / 下载卡住 | 选了 `esp32dev-arduino` 但框架没装；或平台在下载 933MB 的 `toolchain-riscv32-esp` | 本机 2026-12-21 已装 Arduino 框架并验证（跳过非必需的 riscv32，见 §2）；新机器可联网跑一次 `python -m platformio run -e esp32dev-arduino`，或按 [evidence/esp32-arduino-verification.md](evidence/esp32-arduino-verification.md) §4 安装/处理平台 quirks |
| 平台/包锁文件 `PermissionError: ... platforms.lock` / `packages.lock` | 在沙箱里 `~/.platformio` 只读 | `mcu.cmd` 会自动启用 `pio_sandbox`；或按 §9.2 到沙箱外构建。不要手工改全局包 |
| `pip install` 失败、临时目录权限错误 | 沙箱禁止写全局/临时目录 | 本次路线不需要 pip 安装；不要升级全局包；在沙箱外安装 |
| 找不到 COM 口 / 设备黄色感叹号 | 驱动未装、线缆只充电、板子未上电 | 装 CP2102/CH340 驱动；换数据线/USB 口；`.\mcu.cmd detect` 排除蓝牙口 |
| `could not open port 'COMx': PermissionError / Access is denied` | 串口被占用（monitor、串口助手、另一个上传进程） | 关闭占用程序，重插板子；上传前先退出 monitor |
| `Failed to connect to ESP32` / `Connecting........` | 未进下载模式、端口错、波特率过高 | 手动 BOOT+EN；确认 `-Port`；`--baud 115200` 或 `upload_speed = 460800`；检查 GPIO0 是否被拉低 |
| `A fatal error occurred: MD5 of file does not match data in flash` / verify 失败 | 供电/线缆/波特率不稳、Flash 模式/大小不匹配 | 降速到 460800/115200、换线、确认 `--flash-mode dio --flash-freq 40m --flash-size 4MB`（4 MB 板） |
| 串口乱码 | 波特率不一致、选到蓝牙口、复位后启动日志未跟上 | `-Baud 115200`；确认端口；按 EN 复位重看 |
| monitor 能开但没输出 | 程序没跑起来、monitor 打开太晚错过启动、TX/RX 接错 | 按 EN 复位；确认烧录的是当前 env 的固件；换 USB-UART 口 |
| LED 不闪但串口有 `LED ON/OFF` | 板载 LED 不在 GPIO2 或低电平点亮 | 用串口日志判断；改 `LED_PIN`/`LED_GPIO` 或 LED 极性 |
| `src_filter` 警告 | ESP-IDF 不支持 `build_src_filter` | 已从 `esp32dev` 移除；ESP-IDF 用 `src/CMakeLists.txt` 选择源文件 |
| Arduino env 报 `Arduino.h: No such file` / 编译了错的源 | `build_src_filter` 缺失或框架未装 | 确认 `esp32dev-arduino` 环境里有 `build_src_filter = +<arduino_main.cpp>` 且框架已安装 |

## 10. `mcu.ps1` 对 ESP32 的行为约定（给 CLI 维护者）

- `build -Target esp32`：对默认工程（`examples\esp32-blink`）或 `-Project <dir>` 执行 `python -m platformio run`；`-Env` 透传 `-e`。默认 env 是 `esp32dev`（ESP-IDF）。ESP-IDF 工程路径含非 ASCII 字符时会被 `Assert-EspIdfPathAllowed` 快速拦截并提示复制到 ASCII 路径。
- 沙箱检测：`~/.platformio` 不可写时启用 `tools\pio_sandbox`（锁文件 no-op、缓存放 `.pio-state`、**复用**已装 platforms/packages 与 `~/.platformio/penv` 的 IDF venv）。注意：`PLATFORMIO_CORE_DIR` 不要重定向，否则 ESP-IDF 找不到现有 venv，会尝试 `ensurepip` 并失败（已复现）。
- 构建前若检测到 DSH 沙箱且目标 env 是 ESP-IDF（`Assert-EspIdfSandboxAllowed`），提前报错并提示到普通 PowerShell 构建；`-AllowSandbox` 可强制尝试（预期会卡住）。Arduino env 不触发该保护；本机框架已装，2026-12-21 在当前 DSH 会话内验证通过。
- 路径保护：`Assert-EspIdfPathAllowed` 对含非 ASCII 字符的 ESP-IDF 工程路径快速报错并给出 `Copy-Item` + `-Project` 示例；Arduino env 不触发（本次 Arduino 验证仍用的是 ASCII 副本 `C:\mcu\esp32-blink`）。
- `flash -Target esp32 -Port COMx`：`platformio run -d <dir> -t upload --upload-port COMx`（`-Env` 透传）。**CLI 不预检 COM 是否存在/是否被占用**，只把 `--upload-port` 交给 PlatformIO；端口不存在或被占用时由 PlatformIO/esptool 报错（见 §9.3）。上传前请先退出 monitor；显式给 `-Port` 更稳。
- `flash -Method esptool -Firmware <merged.bin> -Address 0x0`：`python -m esptool --chip esp32 --port COMx --baud 921600 write-flash <addr> <fw>`（脚本已用连字符命令）。未给 `-Address` 时会提示默认 0x0 只适用于合并镜像。`-Address` 仅对合并镜像用 0x0；若给单 app `.bin`，需显式 `-Address 0x10000`（并另烧 bootloader/partitions），或校验镜像类型后再决定地址。
- `monitor -Target esp32 -Port COMx -Baud 115200`：`platformio device monitor -d <dir> -p COMx -b Baud`（已在脚本中）。**需要交互式终端**；管道/重定向 stdin 会被 PlatformIO 拒绝。
- `clean -Target esp32`：`platformio run -t clean` 只清当前 env；要同时清 `esp32dev-arduino`，需 `-Env` 或直接删除 `.pio\build`。
- `doctor`：显示 Python/PlatformIO/esptool/pyOCD/OpenOCD、示例工程、串口和探针；串口枚举修复了 `$PID` 变量冲突，COM7 能正常显示。

## 11. 本次验证矩阵

详细记录、原始串口日志、合并镜像与硬件身份见 [evidence/esp32-normal-terminal-verification.md](evidence/esp32-normal-terminal-verification.md)（ESP-IDF，2026-12-20）与 [evidence/esp32-arduino-verification.md](evidence/esp32-arduino-verification.md)（Arduino，2026-12-21）。

| 项 | 状态 |
| --- | --- |
| PlatformIO / esptool / espidf 版本与工具链检查 | ✅ 已验证（见 §1） |
| `platformio.ini` 两个 env、默认 env 配置解析 | ✅ 已验证（`project config` 输出 `default_envs = esp32dev`、两个 env 的 framework） |
| ESP-IDF 端到端构建（普通 PowerShell + ASCII 路径） | ✅ 已验证：全新 141 s、增量 4.41 s；产物 147952/3022172/25904/3072 B |
| kit 中文路径直接构建 | ✅ 防护已验证：CLI 快速报错并提示复制到 ASCII 路径（不会等到编译后期） |
| Arduino 端到端构建（`esp32dev-arduino`） | ✅ 已验证（2026-12-21）：34.11 s，RAM 23208/327680 B、Flash 287613/1310720 B；当前终端内 SCons 构建；框架 4.40000.0 + libs 4.0.0 |
| `UnicodeDecodeError` 根因 | ✅ 字节级根因已验证（GBK build.ninja、`0xce`）；修复 = ASCII 路径；本机在 ASCII 路径构建成功 |
| 合并镜像生成（ESP-IDF `merge-bin`） | ✅ 已验证：0.2 s，213488 B，SHA256 `2D51C2AB…43C5E3` |
| 合并镜像生成（Arduino `merge-bin`） | ✅ 已验证：357120 B，SHA256 `BDEEDB67…61ECE2`，含 `boot_app0.bin@0xe000` |
| PlatformIO 上传（ESP-IDF） | ✅ 已验证：COM7，退出码 0，170.8 s，随后串口输出正常 |
| PlatformIO 上传（Arduino） | ✅ 已验证：COM7，退出码 0，12.46 s，Hash verified，随后串口输出正常 |
| esptool 合并镜像直刷（ESP-IDF） | ✅ 已验证：退出码 0，9 s，随后串口输出正常 |
| esptool 合并镜像直刷（Arduino） | ✅ 已验证：退出码 0，3.7 s，Hash verified，随后串口输出正常 |
| monitor（交互式） | ✅ 已验证：ESP-IDF 与 Arduino 均输出启动日志 + banner + LED ON/OFF；管道 stdin 会被 PlatformIO 拒绝（需交互式终端） |
| 串口输出 | ✅ 已验证：115200 8N1，两个框架的 banner 与 `LED ON`/`LED OFF`；原始输出见 evidence 中 ESP-IDF/Arduino 串口日志 |
| 实物 LED 是否接 GPIO2 | ⚠️ 未用肉眼核对：代码与串口确认 GPIO2 在翻转；LED 引脚/极性需看板子 |
| CP2102 驱动 / 端口枚举 | ✅ 已验证：COM7（`10C4:EA60`）被 detect、esptool、PlatformIO 正常使用 |
| DSH 沙箱内构建 | ⚠️ ESP-IDF 仍不可用：CMake/Ninja 卡在 `Reading CMake configuration...`；CLI 会拦截；普通 PowerShell 已验证。**Arduino env 已验证可在当前 DSH 终端内构建**（SCons） |
| 安装新包 | ✅ Arduino 框架包 `framework-arduinoespressif32` 4.40000.0 与 `...-esp32-libs` 4.0.0 已安装（SHA256 与 PlatformIO registry 一致）；**未安装**平台非必需的 `toolchain-riscv32-esp`（约 933MB，本机通过临时平台补丁跳过）；未改全局 Python 包 |
