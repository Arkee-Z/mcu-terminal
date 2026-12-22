> **历史记录说明**：本次 Windows 验证采集于旧入口时期（当时用 `mcu.cmd`/`mcu.ps1`）；当前统一入口为 `python mcu.py`（Linux/macOS 为 `python3 mcu.py`）。本页命令已按当前 Python CLI 入口整理，原始 `.log` 保留当时的输出。

# ESP32（ESP-IDF）端到端验证记录（Windows，2026-12-20 23:17–23:24）

结论：**ESP32 的 ESP-IDF 构建、PlatformIO 上传、esptool 合并镜像直刷、串口输出和交互式 monitor 均已在本机真实硬件上验证通过。**

## 硬件与环境

- 宿主机：Windows PowerShell 5.1（普通进程，不在 DSH workspace-write 沙箱内）。
- 串口：`COM7`，`USB VID:PID=10C4:EA60`，Silicon Labs CP210x USB to UART Bridge。
- 芯片（`python -m esptool --port COM7 --baud 115200 --connect-attempts 1 chip-id`）：`ESP32-D0WD-V3 (revision v3.1)`，40MHz 晶振，MAC `f4:2d:c9:71:3b:68`。输出见 [esp32-chip-identity.log](esp32-chip-identity.log)；完整输出中 esptool 提示 "ESP32 has no chip ID. Reading MAC address instead."，属正常提示。
- 串口枚举见 [esp32-detect-com7.log](esp32-detect-com7.log)：COM7 + ST-Link 同时可见，doctor/detect 退出码为 0。
- 工程：把 `examples/esp32-blink` 全新复制到纯 ASCII 路径 `C:\mcu\esp32-blink`（原因见 [../esp32.md](../esp32.md) §9.1）。

## 1. 构建（ESP-IDF，默认 env `esp32dev`）

```powershell
cd <kit>
Copy-Item -Recurse examples\esp32-blink C:\mcu\esp32-blink
python mcu.py build -Target esp32 -Project C:\mcu\esp32-blink
```

- 全新副本、首次构建：`BUILD_EXIT=0`，墙钟 **141 s**；PlatformIO 日志见 [esp32-normal-build-summary.txt](esp32-normal-build-summary.txt)。
- 增量构建（同一命令）：`PlatformIO: [SUCCESS] Took 4.41 seconds`。
- 产物：`firmware.bin` 147952 B（SHA256 `78E2FE5E…F28302`）、`firmware.elf` 3022172 B、`bootloader.bin` 25904 B、`partitions.bin` 3072 B。
- 在 kit 中文路径直接构建会被 `mcu.py` 快速拦截并提示复制到 ASCII 路径（`ERROR: ESP-IDF build path contains non-ASCII characters...`）；这是有意加的保护，构建本身使用 `-Project C:\mcu\esp32-blink`。
- 构建输出由普通终端窗口显示；`Start-Transcript` 未完整捕获子进程构建输出，故以摘要文件和上面的实测时间/产物为准。

## 2. esptool 合并镜像

```powershell
cd C:\mcu\esp32-blink
python -m esptool --chip esp32 merge-bin -o merged-idf.bin --flash-mode dio --flash-freq 40m --flash-size 4MB `
  0x1000 .pio\build\esp32dev\bootloader.bin `
  0x8000 .pio\build\esp32dev\partitions.bin `
  0x10000 .pio\build\esp32dev\firmware.bin
```

- `MERGE_EXIT=0`，0.2 s；`merged-idf.bin` = **213488 B**，SHA256 `2D51C2AB…43C5E3`。
- 镜像保存在 [esp32-merged-idf.bin](esp32-merged-idf.bin) 与 `examples/esp32-blink/merged-idf.bin`（两份相同）。

## 3. 烧录 + 串口（两种路径均验证）

Windows 普通终端 中执行（完整摘要见 [esp32-normal-flash-monitor-summary.txt](esp32-normal-flash-monitor-summary.txt)）：

```powershell
# 路径 A：PlatformIO upload（默认）
python mcu.py flash -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink
# 实测：FLASH_PIO_EXIT=0，FLASH_PIO_SECONDS=170.8（包含 PlatformIO 的构建/上传流程）
# 随后串口输出见 esp32-serial-pio.log（含 "ESP-IDF blink..." 和 LED ON/OFF）

# 路径 B：esptool 直刷合并镜像
python mcu.py flash -Target esp32 -Port COM7 -Method esptool -Firmware C:\mcu\esp32-blink\merged-idf.bin -Address 0x0
# 实测：FLASH_ESPTOOL_EXIT=0，FLASH_ESPTOOL_SECONDS=9
# 随后串口输出见 esp32-serial-esptool.log
```

- 两次串口捕获均包含启动 banner、`target=esp32, cores=2`、`LED ON` / `LED OFF`（每 500ms 交替）；`SERIAL_PIO_EVIDENCE=True`、`SERIAL_ESPTOOL_EVIDENCE=True`。
- 捕获方式：Windows 普通终端 中用 pyserial 在 COM7 读 7 秒（辅助脚本在会话 scratch，不随 kit 发布）。读到的原始输出保存在上述两个日志。
- PlatformIO 上传本次耗时较长（170.8 s），esptool 合并镜像直刷更快（9 s）；两条路径均成功，后续可按场景选择。
- 本次烧录后 ESP32 上运行的是 `examples/esp32-blink` 的 ESP-IDF blink 固件（GPIO2 每 500ms 翻转 + 串口打印）。

## 4. 交互式 monitor

在交互式终端（DSH terminal session，非管道 stdin）中执行：

```powershell
python mcu.py monitor -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink
```

实测：PlatformIO 成功打开 `COM7 | 115200 8-N-1`，输出了完整 ESP-IDF 启动日志（bootloader、分区表、`ESP-IDF blink: LED on GPIO2...`、`target=esp32, cores=2`）以及连续的 `LED ON`/`LED OFF`；用 `Ctrl+C` 正常退出。

注意：`pio device monitor` 要求交互式 stdin；在管道/重定向环境（例如自动化后台任务）会报 "requires an interactive terminal on stdin"，这是 PlatformIO 的限制，不是固件或串口故障。串口监视请用Windows 普通终端 窗口。

## 5. 验证边界

- **已验证**：ESP-IDF 构建（ASCII 路径）、`merge-bin`、PlatformIO upload、esptool 合并镜像直刷、串口输出、交互式 monitor、COM7/CP210x 驱动识别。
- **未验证/未实测（截至本次 ESP-IDF 记录）**：Arduino env `esp32dev-arduino`（`framework-arduinoespressif32` 当时未安装）；板载 LED 是否物理接在 GPIO2（串口日志与代码已确认 GPIO2 翻转，实物 LED 需肉眼或原理图确认）；`boot_app0.bin` 相关的 Arduino 合并镜像。**后续进展**：Arduino env 与 Arduino 合并镜像已在 2026-12-21 验证，见 [esp32-arduino-verification.md](esp32-arduino-verification.md)。
- **DSH 沙箱限制仍在**：在 workspace-write 沙箱中，ESP-IDF 的 CMake/Ninja 无法完成（`ninja → cmd.exe`），所以上面的验证都在Windows 普通终端 中完成；沙箱内 CLI 仍会快速拦截并提示（见 [esp32-sandbox-guard.log](esp32-sandbox-guard.log)）。
- **kit 路径限制**：kit 位于含中文的路径，ESP-IDF 构建必须使用纯 ASCII 副本（`-Project C:\mcu\esp32-blink`）；`mcu.py` 已对非 ASCII 的 ESP-IDF 构建路径做快速失败并给出复制命令。Arduino env 不使用 CMake，不受此路径问题影响。

## 文件

- 构建：`esp32-normal-build-summary.txt`、`esp32-merged-idf.bin`
- 烧录/串口：`esp32-normal-flash-monitor-summary.txt`、`esp32-normal-flash-monitor-transcript.log`、`esp32-serial-pio.log`、`esp32-serial-esptool.log`
- 硬件/端口：`esp32-chip-identity.log`、`esp32-detect-com7.log`
- 沙箱/Unicode 背景：`esp32-sandbox-guard.log`、`esp32-trycompile-build.ninja`、`esp32-build-ninja-encoding.txt`、`esp32-check-build-ninja.py`、`esp32-minimal-cmake-ninja-repro.py`、`esp32-session-evidence.md`
