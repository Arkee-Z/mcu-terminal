# macOS 兼容性验证：NUCLEO-F030R8（2026-12-22）

## 结论

在 macOS（Apple Silicon）上使用 Python CLI（`python3 mcu.py`；当时也用过等价的 `mcu.sh` 薄包装）验证了 NUCLEO-F030R8：

- 构建、跨平台 Python/OpenOCD helper 烧录（自动选中板载 ST-Link V2-1）、`Verified OK`；
- 板载 VCP `/dev/cu.usbmodem103` 串口 banner + `LED ON`/`LED OFF`；
- 交互式 `monitor`。

验证过程中发现 macOS 上 ST-Link V2-1 的 USB configuration 未设置，导致 VCP 和探针都不可见；已在 `tools/mcu_lib.py` 加入自动修复，并在 `mcu.py` 的 detect/flash/monitor 及 F030 helper 中调用。macOS 上的 STM32F103（ST-Link V2 / USB-TTL）、ESP32 和工具链安装器此前已验证；原生 Linux 完整流程仍未验证。

## 环境

- 系统：macOS 27.2.1（Darwin 27.2.0，arm64 / Apple Silicon）；Python 3.14.6；PlatformIO Core 6.2.0。
- 平台/工具：`ststm32` 20.0.0、`framework-stm32cubef0` 1.11.6、`toolchain-gccarmnoneeabi` 1.70201.0、
  `tool-openocd` 3.1200.7、pyOCD 0.47.0（经 `tools/pyocd_shim.py`）、pyserial 3.5。
- 硬件：NUCLEO-F030R8（STM32F030R8T6，Cortex-M0，64KB/8KB）；板载 ST-Link V2-1
  （`0483:374B`，ID `066CFF343339415043225136`，`IDCODE = 0x20006440`，Flash 64 KiB）；
  VCP 为 `/dev/cu.usbmodem103`（USART2 PA2/PA3，115200 8N1）；LED LD2 = PA5。

## 发现并修复的 macOS 问题：ST-Link V2-1 configuration 未设置

刚接入 Nucleo 时：

- `python3 mcu.py detect`：没有 `/dev/cu.*` VCP，也没有 ST-Link 探针；
- ioreg 能看到 `STM32 STLink@...`（VID/PID `0483:374b`，序列号 `066C...`），但没有子接口；
- pyusb 显示 `Configuration not set`，`set_configuration(1)` 报 `Other error`；
- OpenOCD 报 `claim interface failed`。

本机用 pyusb 对未配置的 ST-Link 执行 `set_configuration(0)` → `set_configuration(1)` 后，macOS 绑定四个接口：VCP `/dev/cu.usbmodem103` 出现，pyOCD 看到 `NUCLEO-F030R8`，OpenOCD 可烧录。这个现象与 macOS Tahoe / Apple Silicon 上 ST-Link V2-1 在 USB-C 连接下枚举不稳定的已知报告相似。

自动修复实现：

- [`tools/mcu_lib.py`](../../tools/mcu_lib.py) 新增 `ensure_macos_stlink_usb_configuration()`；
  仅 macOS、仅对 0483:374x ST-Link，且仅在设备没有 active configuration 时执行 0→1（失败时 reset 后重试），等待约 1.2 s 让 macOS 创建 VCP；
- `mcu.py` 的 `show_ports_and_probes()`（doctor/detect）、`cmd_flash()`、`cmd_monitor()` 以及
  F030 helper 的 `flash_f030_elf()` / `pyocd_list()` 会调用它；
- 修复成功会打印 `NOTE: macOS ST-Link USB configuration was unset; re-enabled it.`。
- 自动修复日志：[`macos-stlink-auto-repair.log`](macos-stlink-auto-repair.log)（先人为把 configuration 设为 0，再运行 `python3 mcu.py detect`，一次调用内恢复 VCP + 探针）。

> 如果同一问题反复出现（拔插后再次无 VCP/无探针），除本自动修复外，也可尝试把 ST-Link 经 USB 2.0 hub + USB-C→USB-A 转接后接入（社区对 Apple Silicon USB-C 与 ST-Link 兼容性的常见规避方式）；本机尚未验证 hub 方案。

## 结果

### 探测

```sh
python3 mcu.py detect
```

修复后正确显示：

- `/dev/cu.usbmodem103  STM32 STLink`；
- pyOCD 探针 `STM32 STLink 066CFF343339415043225136` / `NUCLEO-F030R8`；
- macOS 虚拟/蓝牙端口仍被过滤。
  日志：[`macos-f030-detect.log`](macos-f030-detect.log)。

### 构建

```sh
python3 mcu.py build -Target stm32 -Project examples/stm32f030r8-blink
```

- `BUILD_EXIT=0`；`[SUCCESS] Took 1.84 seconds`；
  RAM `180 / 8192 B (2.2%)`、Flash `3100 / 65536 B (4.7%)`。
  日志：[`macos-f030-build.log`](macos-f030-build.log)。

### 烧录（跨平台 Python/OpenOCD helper）

```sh
python3 mcu.py flash -Target stm32 -Project examples/stm32f030r8-blink
```

- `FLASH_EXIT=0`；`mcu.py` 先用 PlatformIO 构建，再调用跨平台 helper（不调用 Windows 的 PowerShell `upload_command`）；
- 自动选中 ST-Link `066CFF343339415043225136`；OpenOCD 使用 `board/st_nucleo_f0.cfg`；
- `device id = 0x20006440`、`flash size = 64 KiB`、`** Verified OK **`、`** Resetting Target **`。
  日志：[`macos-f030-flash.log`](macos-f030-flash.log)。
- 另在人为清除 ST-Link USB configuration 后执行同一条 `flash` 命令：`cmd_flash()` 自动修复 configuration（打印 NOTE），随后构建、自动选探针并 `Verified OK`；日志：[`macos-f030-flash-autorepair.log`](macos-f030-flash-autorepair.log)。

### 串口 / monitor

```sh
python3 mcu.py monitor -Target stm32 -Port /dev/cu.usbmodem103 \
  -Project examples/stm32f030r8-blink -Baud 115200
```

- 直接串口捕获到连续 `LED ON`/`LED OFF`（3 次各）；OpenOCD `reset run` 触发启动后捕获到 banner：
  `STM32F030R8 blink: LED on PA5, USART2 115200 8N1 (ST-Link VCP)` + 连续 LED 行。
  日志：[`macos-f030-serial.log`](macos-f030-serial.log)、[`macos-f030-serial-banner.log`](macos-f030-serial-banner.log)。
- 交互式 `monitor` 实测正常输出 `LED ON`/`LED OFF`，`Ctrl+C` 可退出。

## 边界

- ✅ macOS + NUCLEO-F030R8（板载 ST-Link V2-1 + VCP）：构建、自动选探针烧录、串口、monitor。
- ⛔ 未在 macOS 验证：F030 备份恢复、F030 `-Method openocd`/`pyocd` 直刷（原 CLI 限制，F030 走默认 helper）、USB 2.0 hub 规避方案。
- 原生 Linux 完整流程仍未验证。

## 参考（外部报告）

- ST Community：<https://community.st.com/stm32-mcus-boards-and-hardware-tools-26/nucleo-f091rc-st-link-v2-1-enumerates-and-drops-in-a-0-3-s-loop-on-macos-tahoe-apple-silicon-168694>
  （NUCLEO-F091RC 的 ST-LINK/V2-1 在 macOS Tahoe / Apple Silicon 上枚举后掉线，症状类似）
- ST FAQ：<https://community.st.com/t5/stm32-mcus/faq-possible-communication-failure-between-stlink-v3-and-some/tac-p/736830>
  （STLINK-V3 与部分新电脑的 eUSB2 兼容性说明；本文 V2-1 现象不完全相同）
- Electro-Smith 论坛：<https://forum.electro-smith.com/t/flashing-gets-stuck-after-upgrading-to-macos-tahoe-26-0/8792>
  （Apple Silicon USB-C 与 ST-Link 不稳定的讨论；USB 2.0 hub + USB-C→USB-A 转接被报告为可靠规避方式）

这些是外部报告与经验，本机只验证了本页所述的 USB configuration 自动修复以及 F030 烧录/串口/monitor；未验证 hub 方案。
