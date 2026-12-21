# STM32F030R8 blink（NUCLEO-F030R8，LD2 + USART2 串口）

纯终端示例：PlatformIO 构建，ST-Link 烧录，板载 ST-Link VCP（本机 COM8）看串口。
完整说明见 [`../../docs/stm32f030.md`](../../docs/stm32f030.md)。

## 硬件

- 板：NUCLEO-F030R8（STM32F030R8T6，Cortex-M0，64KB Flash / 8KB RAM）。
- 探针：板载 ST-Link V2-1（USB `VID_0483&PID_374B`，唯一 ID `066CFF343339415043225136`，本机 `pyocd list` 显示 `NUCLEO-F030R8`）。
- 串口：板载 ST-Link Virtual COM Port（本机 `COM8`）；USART2 = PA2 TX / PA3 RX，115200 8N1。
- LED：LD2 = PA5，高电平点亮。

> 本机同时连着另一块 STM32F103 + 独立 ST-Link V2。OpenOCD 默认会选到 F103 那个探针，所以本示例的 `platformio.ini` 用 `upload_command` 调用 `tools\flash-stm32f030.ps1`：它会自动找到能识别 STM32F030 的 ST-Link（也可用 `-Probe <serial>` 或环境变量 `MCU_STLINK_SERIAL` 指定），再显式 `adapter serial` 烧录。详见 [docs/stm32f030.md](../../docs/stm32f030.md)。

## 命令（kit 根目录）

```powershell
.\mcu.cmd build   -Target stm32 -Project examples\stm32f030r8-blink
.\mcu.cmd flash   -Target stm32 -Project examples\stm32f030r8-blink
.\mcu.cmd monitor -Target stm32 -Port COM8 -Project examples\stm32f030r8-blink -Baud 115200
```

跨平台 CLI（新增，Python 3；Windows / Linux / macOS）：

```powershell
# Windows（与 mcu.cmd 并存）
python mcu.py flash -Target stm32 -Project examples\stm32f030r8-blink
python mcu.py monitor -Target stm32 -Port COM8 -Project examples\stm32f030r8-blink -Baud 115200
```

```sh
# Linux / macOS：mcu.py 先构建，再用 tools/flash_stm32f030.py 自动选 ST-Link
./mcu.sh flash -Target stm32 -Project examples/stm32f030r8-blink
python3 -m pip install -U platformio pyserial pyocd
# 或直接运行 helper（先 build）：
python3 examples/stm32f030r8-blink/tools/flash_stm32f030.py -Elf examples/stm32f030r8-blink/.pio/build/nucleo_f030r8/firmware.elf
```

- 原 `platformio.ini` 的 `upload_command` 仍是 Windows PowerShell helper（`flash-stm32f030.ps1`），未改动；`mcu.py` **不调用**它，而是走跨平台 Python helper（`flash_stm32f030.py`），所以 Linux/macOS 也能烧录。
- `-Probe <serial>` 或环境变量 `MCU_STLINK_SERIAL` 可强制指定探针。
- 详细说明和平台差异见 [docs/cross-platform.md](../../docs/cross-platform.md)。

串口应看到：

```text
STM32F030R8 blink: LED on PA5, USART2 115200 8N1 (ST-Link VCP)
LED ON
LED OFF
...
```

`COM8` 是本机当前端口号，换机器/重新插拔后以 `.\mcu.cmd detect` 为准。
