# STM32F030R8 blink（NUCLEO-F030R8，LD2 + USART2 串口）

纯终端示例：统一用 Python CLI（`mcu.py`）构建/烧录/监视；PlatformIO 构建，跨平台 Python/OpenOCD helper 选 ST-Link 烧录，板载 ST-Link VCP（本机 COM8）看串口。
完整说明见 [`../../docs/stm32f030.md`](../../docs/stm32f030.md)。

## 硬件

- 板：NUCLEO-F030R8（STM32F030R8T6，Cortex-M0，64KB Flash / 8KB RAM）。
- 探针：板载 ST-Link V2-1（USB `VID_0483&PID_374B`，唯一 ID `066CFF343339415043225136`，`pyocd list` 显示 `NUCLEO-F030R8`）。
- 串口：板载 ST-Link Virtual COM Port（本机 `COM8`；macOS 验证时为 `/dev/cu.usbmodem103`）；USART2 = PA2 TX / PA3 RX，115200 8N1。
- LED：LD2 = PA5，高电平点亮。

> 多个 ST-Link 同时连接时，OpenOCD 默认可能选错探针。`mcu.py` 的 F030 路径会先构建，再用跨平台 helper（`tools/flash_stm32f030.py`）逐个试 `adapter serial`，自动找到能识别 STM32F030 的 ST-Link；可用 `-Probe <serial>` 或环境变量 `MCU_STLINK_SERIAL` 指定。旧 `mcu.cmd` / `pio run -t upload` 仍走 `platformio.ini` 里的 PowerShell `upload_command`（兼容保留）；Python CLI 不调用它。

## 命令（kit 根目录）

Windows（PowerShell/cmd）：

```powershell
python mcu.py build   -Target stm32 -Project examples\stm32f030r8-blink
python mcu.py flash   -Target stm32 -Project examples\stm32f030r8-blink
python mcu.py monitor -Target stm32 -Port COM8 -Project examples\stm32f030r8-blink -Baud 115200
```

Linux / macOS：

```sh
python3 mcu.py build   -Target stm32 -Project examples/stm32f030r8-blink
python3 mcu.py flash   -Target stm32 -Project examples/stm32f030r8-blink
python3 mcu.py monitor -Target stm32 -Port /dev/cu.usbmodem103 -Project examples/stm32f030r8-blink -Baud 115200
```

- `mcu.py flash` 先用 PlatformIO 构建，再调用跨平台 Python helper（`flash_stm32f030.py`）；不调用 Windows 的 PowerShell `upload_command`。
- `-Probe <serial>` 或环境变量 `MCU_STLINK_SERIAL` 可强制指定探针。
- 直接运行 helper（先 build）：`python3 examples/stm32f030r8-blink/tools/flash_stm32f030.py -Elf examples/stm32f030r8-blink/.pio/build/nucleo_f030r8/firmware.elf`
- 详细说明和平台差异见 [docs/cross-platform.md](../../docs/cross-platform.md) 与 [docs/macos.md](../../docs/macos.md)。

串口应看到：

```text
STM32F030R8 blink: LED on PA5, USART2 115200 8N1 (ST-Link VCP)
LED ON
LED OFF
...
```

`COM8` 是本机 Windows 端口号，macOS 为 `/dev/cu.usbmodem*`；换机器/重新插拔后以 `python mcu.py detect`（macOS/Linux：`python3 mcu.py detect`）为准。
