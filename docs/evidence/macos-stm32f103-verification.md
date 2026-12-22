# macOS 兼容性验证：STM32F103 + ST-Link V2 / USB-TTL（2026-12-22）

## 结论

在 macOS（Apple Silicon）上，使用 Python CLI（`python3 mcu.py`；当时也用过等价的 `mcu.sh` 薄包装）验证了 STM32F103 的两条路径：

- **ST-Link V2 路线**：工具链自检、构建、PlatformIO 上传、直接 OpenOCD 烧录、SWD 运行证明；
- **USB-TTL + UART bootloader 路线**（BOOT0=1）：`stm32flash` 串口烧录、串口输出、交互式 `monitor`。

`install_toolchain.py` 也已在本机完整运行通过。ESP32 和 NUCLEO-F030R8 当时未连接，未做 macOS 实测。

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
- 硬件（ST-Link 阶段）：独立 ST-Link V2（`0483:3748`，OpenOCD 显示 `STLINK V2J37S7`，
  唯一 ID `37FF71064E57343676BF1443`）→ STM32F103；`device id = 0x00006410`，
  Flash 64 KiB；PC13 LED。
- 硬件（USB-TTL 阶段）：CH340 USB-TTL（`1A86:7523`，macOS 枚举为
  `/dev/cu.usbserial-10`）接 STM32F103 的 USART1（PA9/PA10），`BOOT0=1`；
  此阶段 `detect` 中未检测到 ST-Link（探针可能已拔掉）。

## 结果

### 工具自检 / 探测

- `python3 mcu.py doctor`：PlatformIO、esptool、pyOCD、pyserial、OpenOCD 均为 OK；
  OpenOCD 路径为 `~/.platformio/packages/tool-openocd/bin/openocd`；`Result: core tools are ready.`。
- `python3 mcu.py detect`：识别到 ST-Link `37FF71064E57343676BF1443`；该 ST-Link 阶段没有 USB-UART（USB-TTL 阶段见后文）。
- **macOS 端口过滤修复**：修复前 `detect` 会把
  `/dev/cu.debug-console`、`/dev/cu.Bluetooth-Incoming-Port` 和几个蓝牙音频设备
  （`hwid == n/a`）当成 USB 串口列出。`mcu.py` 现在把 `hwid` 为空/`n/a` 的虚拟端口归入
  “Skipped Bluetooth/virtual ports”，不再显示为可用串口。
- **可执行位**：本工作区是从别处同步/拷贝的文件，初始没有 POSIX 可执行位，当时 `./mcu.sh`（薄包装）报 `Permission denied`；直接用 `python3 mcu.py` 不受影响。执行
  `chmod +x mcu.sh install-toolchain.sh install_toolchain.py examples/stm32f030r8-blink/tools/flash_stm32f030.py`
  后正常。Git 索引中这些脚本是 `100755`；正常 `git clone` 会保留可执行位。
  如果通过 zip/网盘同步导致权限丢失，需要重新 `chmod +x`。

### 构建

```sh
python3 mcu.py build -Target stm32
```

- 首次（`.pio` 为空）：`BUILD_EXIT=0`，PlatformIO 计时 **5.14 s**。
- 复测（增量）：`[SUCCESS] Took 0.34 seconds`；RAM `116 / 20480 B (0.6%)`，
  Flash `2156 / 65536 B (3.3%)`。
- 产物：`examples/stm32-blink/.pio/build/bluepill_f103c8/firmware.elf` / `firmware.bin`。
- 日志：[`macos-build-f103.log`](macos-build-f103.log)。

### PlatformIO / ST-Link 上传

```sh
python3 mcu.py flash -Target stm32
```

- 首次上传：`FLASH_EXIT=0`，PlatformIO 计时 **32.56 s**，其中自动安装 PlatformIO 的
  `tool-openocd`、`tool-stm32duino`、`tool-stm32flash` 等包；OpenOCD 输出
  `** Programming Started **` / `** Verify Started **` / `** Verified OK **` /
  `** Resetting Target **`。
- 复测上传：`[SUCCESS] Took 1.11 seconds`（`bluepill_f103c8 SUCCESS`）。
- 日志：[`macos-flash-f103-platformio.log`](macos-flash-f103-platformio.log)。

### 直接 OpenOCD 烧录

```sh
python3 mcu.py flash -Target stm32 -Method openocd \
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

### USB-TTL + UART bootloader（BOOT0=1，2026-12-22 后续）

USB-TTL（CH340）接入、BOOT0=1 后：

```sh
python3 mcu.py detect
# /dev/cu.usbserial-10  USB Serial；ST-Link 未连接

python3 mcu.py flash -Target stm32 -Env f103-serial -Port /dev/cu.usbserial-10
```

- `detect` 正确识别 `/dev/cu.usbserial-10`（`hwid` 为 `USB VID:PID=1A86:7523`）；macOS 虚拟/蓝牙端口被过滤。
- 串口烧录：`FLASH_EXIT=0`，PlatformIO/stm32flash 0.7 走 `Interface serial_posix: 115200 8E1`；
  `Device ID: 0x0410 (STM32F10xxx Medium-density)`；`Wrote address 0x08000980 (100.00%) Done.`；
  `Starting execution at address 0x08000000... done.`；首次 2.61 s，捕获日志的复测 1.40 s。
  日志：[`macos-flash-f103-uart.log`](macos-flash-f103-uart.log)。
- 重新进入 bootloader：本机 USB-TTL 的 DTR 脉冲（BOOT0=1 时）可复位进系统 bootloader，
  然后可再次 `flash -Env f103-serial`；不同转接板接线不同，必要时手动按复位。
- 串口输出：app 由 `stm32flash -g` 启动后，`/dev/cu.usbserial-10` 115200 8N1 输出连续
  `LED ON`/`LED OFF`（3 次 ON、3 次 OFF 捕获）。日志：
  [`macos-f103-uart-serial.log`](macos-f103-uart-serial.log)。
- 交互式 monitor：

  ```sh
  python3 mcu.py monitor -Target stm32 -Port /dev/cu.usbserial-10 -Baud 115200
  ```

  实测输出连续 `LED ON`/`LED OFF`，`Ctrl+C` 可退出；banner 只在 app 启动瞬间打印，打开 monitor 较晚会只看到 LED 行。
- 注意：BOOT0=1 时按复位/重新上电会再次进入系统 bootloader，不会自动运行 app；要正常上电运行请把 BOOT0 切回 0。

### 工具链安装器

```sh
python3 install_toolchain.py
```

`INSTALL_EXIT=0`；Python 包均已存在，5 个示例 env 均为 `Already up-to-date`，
结尾 `mcu.py doctor` 通过。日志：[`macos-install-toolchain.log`](macos-install-toolchain.log)。

## 验证边界

- ✅ macOS + ST-Link V2 + STM32F103：构建、PlatformIO 上传、直接 OpenOCD、SWD 运行证明。
- ✅ macOS + USB-TTL（CH340，BOOT0=1）+ STM32F103：UART bootloader 烧录、串口输出、交互式 monitor。
- ✅ macOS：Python CLI（`python3 mcu.py`）的 `doctor/detect/build/flash/monitor`，以及 `install_toolchain.py`（`mcu.sh` 为当时使用的可选薄包装）。
- ⛔ macOS 未验证：ESP32（未连接）、NUCLEO-F030R8（未连接）、`-Method pyocd` 直刷、整片备份恢复。
- 原生 Linux 完整 flow 仍未验证（此前只有 WSL 的 `help/doctor/detect`）。
