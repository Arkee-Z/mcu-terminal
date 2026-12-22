# macOS 兼容性（Apple Silicon 实测）

本页汇总 macOS 上的安装、CLI、三块板子的实测结果和已知问题。macOS 统一使用 Python CLI（`python3 mcu.py`）；`mcu.sh` 是可选的等价薄包装。Windows 原有的 `mcu.cmd` / `mcu.ps1` 仅保留兼容，不再作为文档入口。更细的逐条记录见 [evidence/](evidence/README.md)。

## 验证矩阵

验证环境：macOS 27.2.1（Darwin 27.2.0，arm64 / Apple Silicon）、Python 3.14.6、PlatformIO Core 6.2.0、`ststm32` 20.0.0、`espressif32` 9.0.0。

| 目标 | 验证时的连接 | 已验证内容 | 记录 |
|---|---|---|---|
| STM32F103 | 独立 ST-Link V2（`37FF...`） | 构建；PlatformIO 上传；直接 OpenOCD；SWD 运行证明 | [macos-stm32f103-verification.md](evidence/macos-stm32f103-verification.md) |
| STM32F103 | CH340 USB-TTL `/dev/cu.usbserial-10`，`BOOT0=1` | `-Env f103-serial` 烧录；串口；交互式 monitor | 同上 |
| ESP32 | CP2102 `/dev/cu.usbserial-0001` | ESP-IDF 与 Arduino 的构建/上传/串口/monitor；`merged-idf.bin` / `merged-arduino.bin` esptool 直刷 | [macos-esp32-verification.md](evidence/macos-esp32-verification.md) |
| NUCLEO-F030R8 | 板载 ST-Link V2-1（`066C...`），VCP `/dev/cu.usbmodem103` | 构建；跨平台 helper 自动选探针烧录；banner/串口；交互式 monitor；ST-Link USB configuration 自动修复 | [macos-f030-verification.md](evidence/macos-f030-verification.md) |

> 端口名来自对应验证时；换 USB 口/重启后会变化，一律以 `python3 mcu.py detect` 为准。最后一次验证（2026-12-22）结束时连接的是 NUCLEO-F030R8；STM32F103 和 ESP32 已分别拔插切换。

## 安装与入口

Python 3.9+ 后用安装器（详见 [cross-platform.md](cross-platform.md)）：

```sh
python3 install_toolchain.py            # 首次安装 Python 包 + PlatformIO 平台/框架/工具链
python3 install_toolchain.py --dry-run
```

正常 `git clone` 会保留可执行位。若通过 zip/网盘同步后报 `Permission denied`：

```sh
chmod +x mcu.sh install-toolchain.sh install_toolchain.py \
  examples/stm32f030r8-blink/tools/flash_stm32f030.py
```

入口：`python3 mcu.py <command> ...`（`mcu.sh` 是等价的薄包装，可选）。命令/选项与 Windows 版相同，参数字典见 [README.md](../README.md) 与 `python3 mcu.py help`。

## 各板子验证命令与结果

### STM32F103：ST-Link V2

```sh
python3 mcu.py doctor
python3 mcu.py detect
python3 mcu.py build -Target stm32
python3 mcu.py flash -Target stm32
python3 mcu.py flash -Target stm32 -Method openocd \
  -Firmware examples/stm32-blink/.pio/build/bluepill_f103c8/firmware.elf
```

- 首次构建 5.14 s、增量 0.34 s；RAM 116/20480 B，Flash 2156/65536 B。
- PlatformIO 上传首次 32.56 s（自动安装 `tool-openocd` 等），复测 1.11 s；`** Verified OK **`。
- 直接 OpenOCD 识别 `STLINK V2J37S7`、`device id = 0x00006410`、`flash size = 64 KiB`。
- pyOCD 7 次读取 `0x4001100C` 在 `0x00000000` / `0x00002000` 交替，确认 blink 运行。

### STM32F103：USB-TTL + UART bootloader

条件：CH340 接 USART1（PA9/PA10），`BOOT0=1`。

```sh
python3 mcu.py flash -Target stm32 -Env f103-serial -Port /dev/cu.usbserial-10
python3 mcu.py monitor -Target stm32 -Port /dev/cu.usbserial-10 -Baud 115200
```

- stm32flash 0.7 通过 `serial_posix` 烧录：`Device ID: 0x0410`、`Wrote address 0x08000980 (100.00%) Done.`、`Starting execution at address 0x08000000... done.`；首次 2.61 s，捕获复测 1.40 s。
- 串口 115200 8N1 输出连续 `LED ON`/`LED OFF`；交互式 monitor 正常。
- 本机 USB-TTL 的 DTR 脉冲可在 BOOT0=1 时复位进系统 bootloader，便于重复烧录；其他转接板可能需要手动复位。
- BOOT0=1 时按复位/重新上电会回到系统 bootloader；正常自启动需切回 BOOT0=0。

### ESP32：ESP-IDF / Arduino / esptool

```sh
python3 mcu.py build -Target esp32
python3 mcu.py flash -Target esp32 -Port /dev/cu.usbserial-0001
python3 mcu.py monitor -Target esp32 -Port /dev/cu.usbserial-0001 -Baud 115200

python3 mcu.py build -Target esp32 -Env esp32dev-arduino
python3 mcu.py flash -Target esp32 -Port /dev/cu.usbserial-0001 -Env esp32dev-arduino
python3 mcu.py monitor -Target esp32 -Port /dev/cu.usbserial-0001 -Env esp32dev-arduino -Baud 115200

python3 mcu.py flash -Target esp32 -Port /dev/cu.usbserial-0001 \
  -Method esptool -Firmware examples/esp32-blink/merged-idf.bin -Address 0x0
python3 mcu.py flash -Target esp32 -Port /dev/cu.usbserial-0001 \
  -Method esptool -Firmware examples/esp32-blink/merged-arduino.bin -Address 0x0
```

- ESP-IDF：首次构建 169.80 s；上传 57.14 s；RAM 13692/327680 B，Flash 147405/1048576 B；串口启动日志和 LED 行正常。
- Arduino：构建 5.18 s；上传 6.10 s；RAM 23208/327680 B，Flash 287581/1310720 B；串口 banner 和 LED 行正常。
- `merged-idf.bin`（213488 B）和 `merged-arduino.bin`（357120 B）在 0x0 均 `Hash of data verified`。
- 本次 kit 路径是 ASCII，ESP-IDF 可直接在 kit 内构建；macOS 未测试非 ASCII 路径。Windows 的 CMake/中文路径保护只在 Windows 生效。

### NUCLEO-F030R8

```sh
python3 mcu.py detect
python3 mcu.py build -Target stm32 -Project examples/stm32f030r8-blink
python3 mcu.py flash -Target stm32 -Project examples/stm32f030r8-blink
python3 mcu.py monitor -Target stm32 -Port /dev/cu.usbmodem103 \
  -Project examples/stm32f030r8-blink -Baud 115200
```

- 构建 1.84 s；RAM 180/8192 B，Flash 3100/65536 B。
- `mcu.py flash` 用 PlatformIO 构建后调用跨平台 Python helper，自动选中板载 ST-Link `066CFF343339415043225136`；`device id = 0x20006440`、`flash size = 64 KiB`、`** Verified OK **`。F030 不调用 Windows 的 PowerShell `upload_command`。
- VCP 串口输出 banner `STM32F030R8 blink: LED on PA5, USART2 115200 8N1 (ST-Link VCP)` 和 `LED ON`/`LED OFF`；交互式 monitor 正常。
- F030 的 `-Method openocd` / `pyocd` 直刷仍不支持；备份恢复继续用 `backups/README.md` 的显式 OpenOCD 命令。

## macOS ST-Link V2-1 USB configuration 问题

首次接入 NUCLEO-F030R8 时遇到：

- ioreg 能看到 `STM32 STLink`（`0483:374b`，序列号 `066C...`），但没有 VCP、没有 ST-Link 探针；
- pyusb 报 `Configuration not set`，`set_configuration(1)` 失败；OpenOCD 报 `claim interface failed`。

本机通过 `set_configuration(0)` → `set_configuration(1)` 让 macOS 重新绑定接口后恢复。项目已内置自动修复：

- [`tools/mcu_lib.py`](../tools/mcu_lib.py)：`ensure_macos_stlink_usb_configuration()`，仅 macOS、仅未配置的 ST-Link V2/V2-1/V3 等设备；
- `mcu.py` 的 detect/doctor、flash、monitor 与 F030 helper 会在需要前调用；
- 成功时打印 `NOTE: macOS ST-Link USB configuration was unset; re-enabled it.`；
- 依赖 `pyusb`（通常随 `pyocd` 安装）。已通过人为清除 configuration 再跑 `detect`/`flash` 验证自动恢复。

已知 macOS Tahoe / Apple Silicon 的 USB-C 与 ST-Link V2-1 存在枚举不稳定的社区报告；如果拔插后问题反复，可尝试经 USB 2.0 hub + USB-C→USB-A 转接（本机未验证 hub 方案）。参考：

- [ST Community：NUCLEO-F091RC ST-LINK/V2-1 enumerates and drops on macOS Tahoe](https://community.st.com/stm32-mcus-boards-and-hardware-tools-26/nucleo-f091rc-st-link-v2-1-enumerates-and-drops-in-a-0-3-s-loop-on-macos-tahoe-apple-silicon-168694)
- [ST FAQ：Possible communication failure between STLINK-V3 and some recent computers](https://community.st.com/t5/stm32-mcus/faq-possible-communication-failure-between-stlink-v3-and-some/tac-p/736830)
- [Electro-Smith：Flashing gets stuck after upgrading to macOS Tahoe 26.0](https://forum.electro-smith.com/t/flashing-gets-stuck-after-upgrading-to-macos-tahoe-26-0/8792)

## 端口与串口

- macOS 串口通常是 `/dev/cu.usbserial-*`（CP2102/CH340）、`/dev/cu.usbmodem*`（ST-Link VCP 等）。
- `detect` 会过滤 `hwid == n/a` 的虚拟/蓝牙/音频端口（如 `/dev/cu.debug-console`、Bluetooth 端口）。如果确实要使用一个没有 USB VID/PID 的串口，直接显式传 `-Port`。
- monitor 需要交互式终端；`Ctrl+C` 退出。ESP32/F030 的串口需要 USB-UART/VCP；STM32F103 的独立 ST-Link V2 没有 VCP，需外接 USB-TTL 才能看串口。
- 串口没出现时先看 `python3 mcu.py detect`，再参考 [troubleshooting.md](troubleshooting.md) 的驱动说明。

## 未验证 / 限制

- 原生 Linux 完整流程未验证（WSL 仅验证过 `help/doctor/detect`）；本页只覆盖 macOS。
- macOS 上未验证：`-Method pyocd` 直刷、整片备份恢复、USB 2.0 hub 规避方案、非 ASCII 工程路径构建。
- 原始固件备份 `backups/*.bin` 只本地保存、不随仓库发布；从 GitHub 克隆后需自行备份。
- F103/F030 的备份恢复仍按 [backups/README.md](../backups/README.md)；不要用 chip erase / mass erase 排错。

## 证据索引

- STM32F103 + ST-Link V2 / USB-TTL：[macos-stm32f103-verification.md](evidence/macos-stm32f103-verification.md)
- ESP32：[macos-esp32-verification.md](evidence/macos-esp32-verification.md)
- NUCLEO-F030R8 + ST-Link V2-1 USB configuration 修复：[macos-f030-verification.md](evidence/macos-f030-verification.md)
- 全部日志目录：[evidence/README.md](evidence/README.md)
