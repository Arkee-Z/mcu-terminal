> **历史记录说明**：本次 Windows 验证采集于旧入口时期（当时用 `mcu.cmd`/`mcu.ps1`）；当前统一入口为 `python mcu.py`（Linux/macOS 为 `python3 mcu.py`）。本页命令已按当前 Python CLI 入口整理，原始 `.log` 保留当时的输出。

# ESP32 Arduino env 验证记录（2026-12-21）

## 结论

`esp32dev-arduino` 的构建、PlatformIO 上传、串口输出、交互式 monitor，以及
Arduino 合并镜像（含 `boot_app0.bin`）的 esptool 直刷，均已在本机
ESP32-D0WD-V3 上验证通过。

- 板子：ESP32-D0WD-V3 rev3.1，40MHz 晶振，MAC `f4:2d:c9:71:3b:68`，4MB Flash
- 端口：`COM7`（CP210x `10C4:EA60`）
- 工程副本：`C:\mcu\esp32-blink`（ASCII 路径；从 `examples\esp32-blink` 同步）
- 环境：`platform = espressif32@9.0.0`，`framework = arduino`，板型 `esp32dev`
- Arduino 框架：`framework-arduinoespressif32` 4.40000.0 + `framework-arduinoespressif32-esp32-libs` 4.0.0
- 工具链：`toolchain-xtensa-esp-elf` 15.2.0+20251204（已装）；PlatformIO 使用的 `tool-esptool` 2.50400.0（esptool 5.4.0）
- 全局 esptool：5.7.0（直刷/合并镜像用）

## 1. 构建

```powershell
python mcu.py build -Target esp32 -Env esp32dev-arduino -Project C:\mcu\esp32-blink
```

实测：`BUILD_EXIT=0`，PlatformIO 计时 **34.11 s**；Arduino env 用 SCons，不使用
ESP-IDF 的 CMake/Ninja，所以本次在当前终端（DSH 会话）内直接完成。完整日志见
[`esp32-arduino-build.log`](esp32-arduino-build.log)。

```text
RAM:   [=         ]   7.1% (used 23208 bytes from 327680 bytes)
Flash: [==        ]  21.9% (used 287613 bytes from 1310720 bytes)
========================= [SUCCESS] Took 34.11 seconds =========================
esp32dev-arduino  SUCCESS   00:00:34.106
```

产物在 `C:\mcu\esp32-blink\.pio\build\esp32dev-arduino\`：

| 文件 | 大小 |
|---|---:|
| `bootloader.bin` | 23584 B |
| `partitions.bin` | 3072 B |
| `firmware.bin` | 291584 B |
| `firmware.elf` | 6106716 B |

## 2. PlatformIO 上传（推荐）

```powershell
python mcu.py flash -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink -Env esp32dev-arduino
```

实测：`FLASH_EXIT=0`，**12.46 s**；esptool 自动进入下载模式，写入并校验：

```text
Writing '...bootloader.bin' at 0x00001000...
Writing '...partitions.bin' at 0x00008000...
Writing '...\tools\partitions\boot_app0.bin' at 0x0000e000...
Writing '...firmware.bin' at 0x00010000...
...
Hash of data verified.
Hard resetting via RTS pin...
========================= [SUCCESS] Took 12.46 seconds =========================
```

完整日志见 [`esp32-arduino-flash.log`](esp32-arduino-flash.log)。

随后用 pyserial 读 COM7（115200 8N1）；复位后输出：

```text
rst:0x1 (POWERON_RESET),boot:0x13 (SPI_FAST_FLASH_BOOT)
...
ESP32 Arduino blink: LED on GPIO2, serial 115200 8N1
LED ON
LED OFF
...
```

原始串口输出保存为 [`esp32-arduino-serial.log`](esp32-arduino-serial.log)（banner 1 次，`LED ON`/`LED OFF` 各 5 次）。

**交互式 monitor** 也实测通过：

```powershell
python mcu.py monitor -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink -Env esp32dev-arduino -Baud 115200
```

观察到 ESP32 启动日志、`ESP32 Arduino blink: LED on GPIO2, serial 115200 8N1` 以及连续 `LED ON`/`LED OFF`，`Ctrl+C` 可退出。`monitor` 需要交互式终端。

## 3. Arduino 合并镜像 + esptool 直刷

`boot_app0.bin` 在框架包中：
`%USERPROFILE%\.platformio\packages\framework-arduinoespressif32\tools\partitions\boot_app0.bin`。

```powershell
cd C:\mcu\esp32-blink
python -m esptool --chip esp32 merge-bin -o merged-arduino.bin `
  --flash-mode dio --flash-freq 40m --flash-size 4MB `
  0x1000 .pio\build\esp32dev-arduino\bootloader.bin `
  0x8000 .pio\build\esp32dev-arduino\partitions.bin `
  0xe000 "$env:USERPROFILE\.platformio\packages\framework-arduinoespressif32\tools\partitions\boot_app0.bin" `
  0x10000 .pio\build\esp32dev-arduino\firmware.bin
```

实测：`MERGE_EXIT=0`；`merged-arduino.bin` = **357120 B**，SHA256
`BDEEDB67B28916C016E5A60F4FF9128AEBD5EE969BB8A3CCAD008CF1C861ECE2`。
日志见 [`esp32-arduino-merge.log`](esp32-arduino-merge.log)。
镜像副本：[`esp32-arduino-merged.bin`](esp32-arduino-merged.bin) 与
`examples/esp32-blink/merged-arduino.bin`。

直接烧录到 0x0：

```powershell
python mcu.py flash -Target esp32 -Port COM7 -Method esptool -Firmware C:\mcu\esp32-blink\merged-arduino.bin -Address 0x0
```

实测：`ESPTOOL_FLASH_EXIT=0`，3.7 s，`Hash of data verified`；随后串口再次输出
Arduino banner 与 `LED ON/LED OFF`（各 4 次）。日志见
[`esp32-arduino-esptool-flash.log`](esp32-arduino-esptool-flash.log)、
[`esp32-arduino-esptool-serial.log`](esp32-arduino-esptool-serial.log)。

## 4. 框架安装说明与限制（重要）

- `framework-arduinoespressif32` / `...-esp32-libs` 是本次通过 PlatformIO registry
  的 tarball 安装的（Registry 元数据 SHA256 分别为
  `57d395638cb72a72f762ba7c1ab0770a7277f410dee0a61368953cd11efd8787` 和
  `b1b835996db829ec82fbacaaf7c6cb20b4a5b13d88f238ce9d32190f4edffb16`，下载后复核一致）。
- 平台 `espressif32@9.0.0` 的 `platform.py` 把 `toolchain-riscv32-esp` 声明为
  Arduino 环境的非可选包（Windows 包约 933 MB），但 **`esp32dev` 是 Xtensa，不使用
  RISC-V 工具链**。首次构建时该下载在慢速 GitHub 链路上长时间停在 0%/仅部分数据；
  为完成验证，本机临时在
  `%USERPROFILE%\.platformio\platforms\espressif32\platform.py` 中为
  Arduino + `esp32` 跳过 `toolchain-riscv32-esp`（原文件备份在
  `.tmp-work\espressif32-platform.py.orig`，属于会话临时文件，不随仓库发布；
  改动样例见 [`espressif32-9.0.0-skip-riscv32-arduino.patch`](espressif32-9.0.0-skip-riscv32-arduino.patch)）。
  当前本机**没有安装**该 RISC-V 工具链；Arduino 构建实际使用的是已安装的
  `toolchain-xtensa-esp-elf`。如果重装/升级 espressif32 平台，需要重新处理此问题，
  或者等待该 933 MB 包下载完成。
- 本次验证使用了安装后的 Arduino 框架包；`python mcu.py build` 首次构建仍在当前终端内成功
  （Arduino 是 SCons，不受 DSH 的 CMake/Ninja 限制；ESP-IDF 仍需普通终端）。
- Arduino 的 `firmware.bin` 不能单独写到 0x0；必须使用含 `bootloader.bin`、
  `partitions.bin`、`boot_app0.bin` 的合并镜像（或直接用 PlatformIO upload）。
- 实物 LED 是否确在 GPIO2 仍只由串口 `LED ON/OFF` 佐证，未用肉眼核对。
