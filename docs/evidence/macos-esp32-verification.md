# macOS 兼容性验证：ESP32（2026-12-22）

## 结论

在 macOS（Apple Silicon）上使用 Python CLI（`python3 mcu.py`；当时也用过等价的 `mcu.sh` 薄包装），对经典 ESP32 DevKit
（CP2102 USB-UART）验证了：

- **ESP-IDF env**：构建、PlatformIO 上传、串口输出、交互式 monitor；
- **Arduino env**：构建、PlatformIO 上传、串口输出、交互式 monitor；
- **esptool 直刷**：`merged-idf.bin` 与 `merged-arduino.bin` 两个合并镜像在 0x0 写入并校验通过。

## 环境

- 系统：macOS 27.2.1（Darwin 27.2.0，arm64 / Apple Silicon）；Python 3.14.6；PlatformIO Core 6.2.0。
- 平台/框架：`espressif32` 9.0.0、`framework-espidf` 6.1.1、Arduino 框架 4.40000.0 + `esp32-libs` 4.0.0；
  全局 esptool 5.7.0（PlatformIO 内部 esptool 5.4.0）、pyserial 3.5。
- 硬件：ESP32 DevKit（经典 ESP32，boot 日志显示 chip revision v3.1、4MB Flash），
  CP2102 USB-UART，macOS 端口 `/dev/cu.usbserial-0001`（`10C4:EA60`）。没有 ST-Link 探针。

## 结果

### 探测

`python3 mcu.py detect` 正确识别 `/dev/cu.usbserial-0001`（CP2102 USB to UART Bridge Controller）；
`/dev/cu.debug-console`、Bluetooth 和蓝牙音频等 `hwid == n/a` 端口仍被过滤为 skipped。
日志：[`macos-detect-esp32.log`](macos-detect-esp32.log)。

### ESP-IDF（默认 env）

```sh
python3 mcu.py build -Target esp32
python3 mcu.py flash -Target esp32 -Port /dev/cu.usbserial-0001
python3 mcu.py monitor -Target esp32 -Port /dev/cu.usbserial-0001 -Baud 115200
```

- 首次构建（`.pio` 为空）：`BUILD_EXIT=0`，PlatformIO 计时 **169.80 s**；
  RAM `13692 / 327680 B (4.2%)`、Flash `147405 / 1048576 B (14.1%)`。
  日志：[`macos-esp32-build-idf.log`](macos-esp32-build-idf.log)。
- PlatformIO 上传：`FLASH_EXIT=0`，**57.14 s**；esptool 写入 bootloader/partitions/app 并校验
  `Hash of data verified`；`Hard resetting via RTS pin...`。
  日志：[`macos-esp32-flash-platformio.log`](macos-esp32-flash-platformio.log)。
- 串口（115200 8N1）：启动日志显示 `ESP-IDF 6.1.1`、`chip revision: v3.1`、
  `SPI Flash Size: 4MB`、`ESP-IDF blink: LED on GPIO2, serial 115200 8N1`、
  `target=esp32, cores=2` 以及 `LED ON`/`LED OFF`。
  日志：[`macos-esp32-serial-idf.log`](macos-esp32-serial-idf.log)
  （原始 log 前部含 ESP32 ROM 复位噪声，尾部为完整启动日志和 LED 行）。
- 交互式 monitor：`python3 mcu.py monitor -Target esp32 ...` 实测持续输出 `LED ON`/`LED OFF`，`Ctrl+C` 可退出。

### Arduino env

```sh
python3 mcu.py build -Target esp32 -Env esp32dev-arduino
python3 mcu.py flash -Target esp32 -Port /dev/cu.usbserial-0001 -Env esp32dev-arduino
python3 mcu.py monitor -Target esp32 -Port /dev/cu.usbserial-0001 -Env esp32dev-arduino -Baud 115200
```

- 构建：`[SUCCESS] Took 5.18 seconds`；RAM `23208 / 327680 B (7.1%)`、
  Flash `287581 / 1310720 B (21.9%)`。
  日志：[`macos-esp32-build-arduino.log`](macos-esp32-build-arduino.log)。
- PlatformIO 上传：`[SUCCESS] Took 6.10 seconds`，`Hash of data verified`。
  日志：[`macos-esp32-flash-arduino.log`](macos-esp32-flash-arduino.log)。
- 串口：输出 `ESP32 Arduino blink: LED on GPIO2, serial 115200 8N1` 和 `LED ON`/`LED OFF`。
  日志：[`macos-esp32-serial-arduino.log`](macos-esp32-serial-arduino.log)。
- 交互式 monitor（带 `-Env esp32dev-arduino`）：实测正常输出 LED 行。

### esptool 合并镜像直刷

```sh
python3 mcu.py flash -Target esp32 -Port /dev/cu.usbserial-0001 \
  -Method esptool -Firmware examples/esp32-blink/merged-idf.bin -Address 0x0
python3 mcu.py flash -Target esp32 -Port /dev/cu.usbserial-0001 \
  -Method esptool -Firmware examples/esp32-blink/merged-arduino.bin -Address 0x0
```

- `merged-idf.bin`（213488 B）：写入 0x00000000，`Hash of data verified`，退出码 0。
  日志：[`macos-esp32-esptool-merged-idf.log`](macos-esp32-esptool-merged-idf.log)。
- `merged-arduino.bin`（357120 B）：写入 0x00000000，`Hash of data verified`，退出码 0。
  日志：[`macos-esp32-esptool-merged-arduino.log`](macos-esp32-esptool-merged-arduino.log)。
- 直刷走全局 `python3 -m esptool`（5.7.0）；PlatformIO 上传使用平台自带 esptool（5.4.0）。

## 说明与边界

- 本次 kit 路径 `/Users/arkee/.../mcu-terminal` 是纯 ASCII；macOS 上 ESP-IDF 可以直接在 kit 内构建。
  Windows 的 CMake/中文路径保护只在 Windows 生效，macOS 未测试中文路径场景。
- 当前测试机上只有 ESP32 和 CP2102；NUCLEO-F030R8 未在 macOS 上验证。
- 最后一次烧录是 Arduino 合并镜像 `merged-arduino.bin`（直接 esptool），之后串口/monitor 均正常；
  默认 env 可用 `python3 mcu.py flash -Target esp32 -Port /dev/cu.usbserial-0001` 重新烧回。
