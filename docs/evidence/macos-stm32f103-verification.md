# macOS 兼容性验证：STM32F103 + ST-Link V2（2026-12-22）

## 结论

在 macOS（Apple Silicon）上，使用跨平台 CLI `mcu.py` / `mcu.sh`，通过独立
**ST-Link V2** 对 STM32F103 完成了：工具链自检、构建、PlatformIO 上传、
直接 OpenOCD 烧录、以及 SWD 运行证明。`install-toolchain.sh` 也已在本机完整运行通过。

本机没有连接 USB-UART（ST-Link V2 适配器没有虚拟串口），因此 **F103 串口输出 /
`monitor` 未在 macOS 上验证**；ESP32 和 NUCLEO-F030R8 当时也未连接，未做 macOS 实测。

## 环境

- 系统：macOS 27.2.1（Darwin 27.2.0，arm64 / Apple Silicon）
- Python：3.14.6（pyenv `~/.pyenv/versions/3.14.6/bin/python3`）
- PlatformIO Core：6.2.0
- 平台/工具：
  - `ststm32` 20.0.0（Windows 验证时为 20.1.0）
  - `framework-stm32cubef1` 1.8.7
  - `toolchain-gccarmnoneeabi` 1.70201.0
  - `tool-openocd` 3.1200.7（首次上传时由 PlatformIO 自动安装）
  - `pyocd` 0.47.0（经 `tools/pyocd_shim.py`）、`esptool` 5.7.0、`pyserial` 3.5
- 硬件：独立 ST-Link V2（`0483:3748`，OpenOCD 显示 `STLINK V2J37S7`，
  唯一 ID `37FF71064E57343676BF1443`）→ STM32F103；`device id = 0x00006410`，
  Flash 64 KiB；PC13 LED。没有连接 USB-UART。

## 结果

### 工具自检 / 探测

- `./mcu.sh doctor`：PlatformIO、esptool、pyOCD、pyserial、OpenOCD 均为 OK；
  OpenOCD 路径为 `~/.platformio/packages/tool-openocd/bin/openocd`；`Result: core tools are ready.`。
- `./mcu.sh detect`：识别到 ST-Link `37FF71064E57343676BF1443`；没有 USB-UART。
- **macOS 端口过滤修复**：修复前 `detect` 会把
  `/dev/cu.debug-console`、`/dev/cu.Bluetooth-Incoming-Port` 和几个蓝牙音频设备
  （`hwid == n/a`）当成 USB 串口列出。`mcu.py` 现在把 `hwid` 为空/`n/a` 的虚拟端口归入
  “Skipped Bluetooth/virtual ports”，不再显示为可用串口。
- **可执行位**：本工作区是从别处同步/拷贝的文件，初始没有 POSIX 可执行位，
  `./mcu.sh` 报 `Permission denied`；执行
  `chmod +x mcu.sh install-toolchain.sh install_toolchain.py examples/stm32f030r8-blink/tools/flash_stm32f030.py`
  后正常。Git 索引中这些脚本是 `100755`；正常 `git clone` 会保留可执行位。
  如果通过 zip/网盘同步导致权限丢失，需要重新 `chmod +x`。

### 构建

```sh
./mcu.sh build -Target stm32
```

- 首次（`.pio` 为空）：`BUILD_EXIT=0`，PlatformIO 计时 **5.14 s**。
- 复测（增量）：`[SUCCESS] Took 0.34 seconds`；RAM `116 / 20480 B (0.6%)`，
  Flash `2156 / 65536 B (3.3%)`。
- 产物：`examples/stm32-blink/.pio/build/bluepill_f103c8/firmware.elf` / `firmware.bin`。
- 日志：[`macos-build-f103.log`](macos-build-f103.log)。

### PlatformIO / ST-Link 上传

```sh
./mcu.sh flash -Target stm32
```

- 首次上传：`FLASH_EXIT=0`，PlatformIO 计时 **32.56 s**，其中自动安装 PlatformIO 的
  `tool-openocd`、`tool-stm32duino`、`tool-stm32flash` 等包；OpenOCD 输出
  `** Programming Started **` / `** Verify Started **` / `** Verified OK **` /
  `** Resetting Target **`。
- 复测上传：`[SUCCESS] Took 1.11 seconds`（`bluepill_f103c8 SUCCESS`）。
- 日志：[`macos-flash-f103-platformio.log`](macos-flash-f103-platformio.log)。

### 直接 OpenOCD 烧录

```sh
./mcu.sh flash -Target stm32 -Method openocd \
  -Firmware examples/stm32-blink/.pio/build/bluepill_f103c8/firmware.elf
```

- 退出码 0；OpenOCD 识别 `STLINK V2J37S7 (API v2) VID:PID 0483:3748`、
  `device id = 0x00006410`、`flash size = 64 KiB`、`** Verified OK **`。
- 日志：[`macos-flash-f103-openocd.log`](macos-flash-f103-openocd.log)。

### SWD 运行证明（无串口时的替代证据）

```sh
python3 tools/pyocd_shim.py commander -t stm32f103rc -M attach -c "go" \
  -c "sleep 500" -c "read32 0x4001100C" ...（共 7 次）
```

7 次 `GPIOC->ODR`（`0x4001100C`）读数在 `0x00000000` 与 `0x00002000` 之间交替，
说明 PC13 LED 在按 500 ms 翻转、固件正在运行。日志：
[`macos-swd-samples.log`](macos-swd-samples.log)。

### 工具链安装器

```sh
./install-toolchain.sh
```

`INSTALL_EXIT=0`；Python 包均已存在，5 个示例 env 均为 `Already up-to-date`，
结尾 `mcu.py doctor` 通过。日志：[`macos-install-toolchain.log`](macos-install-toolchain.log)。

## 验证边界

- ✅ macOS + ST-Link V2 + STM32F103：构建、PlatformIO 上传、直接 OpenOCD、SWD 运行证明。
- ✅ macOS：`mcu.sh`、`mcu.py doctor/detect/build/flash`、`install-toolchain.sh`。
- ⛔ macOS 未验证：F103 串口 / `monitor`（无 USB-UART）、F103 UART bootloader（无 CH340）、
  ESP32（未连接）、NUCLEO-F030R8（未连接）、`-Method pyocd` 直刷。
- 原生 Linux 完整 flow 仍未验证（此前只有 WSL 的 `help/doctor/detect`）。
