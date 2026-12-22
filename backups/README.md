# STM32 原始 Flash 备份（仅本地保留）

> **发布说明**：原始固件 `*.bin` 只保留在这台机器的 `backups\` 目录中，**不提交到 GitHub 公开仓库**（已由 `.gitignore` 排除）。本 README 和 `SHA256SUMS.txt` 记录备份的哈希，便于日后核对；从 GitHub 克隆仓库不会得到这些厂商演示固件。自己覆盖新板子前，请先按本文的方法备份。

## 1. STM32F103（外接 ST-Link V2）

| 项目 | 值 |
|---|---|
| 文件 | `stm32f103rc-64k-original-20261220-225446.bin` |
| 大小 | 65536 字节（`0x10000`，完整 64KB） |
| 基地址 | `0x08000000` |
| SHA256 | `9CA0BBC9CB5998E0D352B0F92B7B03D32E4B22AAE415C8BC64DD208BBA1A3650` |
| 目标 | STM32F10x 中容量（`DBGMCU_IDCODE` @ `0xE0042000` = `0x00006410`，DEV_ID `0x410`）；Flash 容量寄存器 @ `0x1FFFF7E0` = `0xFFFF0040` → **64KB** |
| 探针 | ST-Link V2（USB `VID_0483&PID_3748`），pyOCD 名称 `STM32 STLink`，唯一 ID `37FF71064E57343676BF1443` |
| 采集时间 | 2026-12-20 22:54:46（Asia/Shanghai） |
| 采集方式 | `pyocd_shim.py commander -t stm32f103rc -M attach -c "savemem 0x08000000 0x10000 mcu-terminal/backups/<file>"`，随后 `Get-FileHash -Algorithm SHA256` |

### 校验

- 覆盖芯片前，用同一条 `savemem` 命令独立读取两次；两个文件均为 65536 字节，SHA256 完全相同（`9CA0BBC9…3650`）。
- 覆盖后再次用 OpenOCD 把本备份写回 `0x08000000`，OpenOCD 报告 `device id = 0x00006410`、`flash size = 64 KiB`、`** Verified OK **`；随后用 pyOCD `savemem` 回读 64KB，SHA256 与备份完全一致。回读文件只保存在临时目录，未纳入 kit。
- 验证后芯片已重新烧回 `examples/stm32-blink` 的固件（即当前芯片内容不是本备份）。

### 原始固件是什么

备份包含 Keil MCBSTM32 的 “USB Memory Device” 演示固件，可读字符串包括：

- `STM32x_USB`
- `FAT12`
- `This is a USB Memory Device demonstration for the Keil MCBSTM32 Board with ST STM32F103RBT6.`

它是示例/演示固件，不是生产固件；65536 字节中有 10965 字节非 `0xFF`。原固件字符串提到的 `STM32F103RBT6` 是 128KB 型号，但实测 Flash 容量寄存器只有 64KB，因此以芯片读数（64KB 中容量）为准，板型不能仅凭这些信息确定。

### 恢复

推荐用 kit 的 CLI（STM32 的 `-Firmware` 默认走 OpenOCD，按扇区擦除，不做 mass erase/option bytes）：

```powershell
# 在 mcu-terminal 根目录；仅在本地存在该备份文件时可用
python mcu.py flash -Target stm32 -Firmware backups\stm32f103rc-64k-original-20261220-225446.bin
```

等价的手工 OpenOCD 命令见 [docs/stm32.md](../docs/stm32.md) 的“备份与恢复”一节。
**不要**用 `-Method pyocd -Firmware <64KB .bin>` 恢复：pyOCD 内置的 `stm32f103rc` 目标按 256KB/2KB 页建模，实测会把 64KB 备份写坏（见文档）。

> 恢复只走 ST-Link + OpenOCD；UART bootloader/CH340 不用于整片恢复。当前 F103 为串口验证处于 BOOT0 高（下载模式）；写回原固件后要把 BOOT0 切回 0 并复位/重新上电，恢复的 Keil 演示才会运行（本轮未重跑恢复）。

## 2. STM32F030R8（NUCLEO-F030R8，板载 ST-Link V2-1）

| 项目 | 值 |
|---|---|
| 文件 | `stm32f030r8-64k-original-20261221-002201.bin` |
| 大小 | 65536 字节（`0x10000`，完整 64KB） |
| 基地址 | `0x08000000` |
| SHA256 | `E588684F1DC2551BD9D74D1B57A3D41AB1575ED674923C684BB6DC0E6289C4B6` |
| 目标 | NUCLEO-F030R8（STM32F030R8T6，Cortex-M0，64KB Flash / 8KB RAM）；SWD DPIDR `0x0bb11477` |
| 探针 | 板载 ST-Link V2-1（USB `VID_0483&PID_374B`），唯一 ID `066CFF343339415043225136`；`pyocd list` 显示 `NUCLEO-F030R8` |
| 采集时间 | 2026-12-21 00:22:01（Asia/Shanghai） |
| 采集方式 | OpenOCD 显式探针：`openocd -s <tool-openocd>/openocd/scripts -f board/st_nucleo_f0.cfg -c "adapter serial 066CFF343339415043225136" -c "init; reset halt; dump_image {<file>} 0x08000000 0x10000; shutdown"` |
| 串口 | 板载 ST-Link VCP（本机 `COM8`），STM32 USART2 = PA2/PA3，115200 8N1 |

### 原始固件是什么

备份是一个出厂测试/演示固件（不是生产固件）。可读字符串包括：

```text
FAIL @ MB1136 Arduino CN5&CN9[D15~D2]
FAIL @ MB1136 Arduino CN8[A0~A5]
FAIL @ MB1136 Extension CN7&CN10
FAIL @ MB1136 32k crystal
```

覆盖前已确认它是测试程序，因此可以安全覆盖为 blink 示例。

### 恢复

本板的备份可用 OpenOCD 显式探针写回（`board/st_nucleo_f0.cfg`；不要用 pyOCD 的 F103 目标）：

```powershell
# 示例：把 <backup.bin> 写回 F030；按实际文件名替换
$ocd = "$env:USERPROFILE\.platformio\packages\tool-openocd\bin\openocd.exe"
$sc  = "$env:USERPROFILE\.platformio\packages\tool-openocd\openocd\scripts"
& $ocd -s $sc -f board/st_nucleo_f0.cfg -c "adapter serial 066CFF343339415043225136" `
  -c "program {backups/stm32f030r8-64k-original-20261221-002201.bin} 0x08000000 verify reset; shutdown"
```

本机 F030 的原始固件恢复结果见 [docs/evidence](../docs/evidence/) 中的验证记录；验证后芯片已重新烧回 `examples/stm32f030r8-blink` 的 blink 固件。
