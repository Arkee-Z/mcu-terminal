# ESP32 blink（GPIO2 + 串口 115200）

纯终端 ESP32 示例：PlatformIO 构建，PlatformIO 或 esptool 烧录，`device monitor` 看串口。
完整中文路线、esptool 偏移、BOOT/EN、驱动和故障排查见 [`../../docs/esp32.md`](../../docs/esp32.md)。

## 环境

| env | 框架 | 源文件 | 备注 |
| --- | --- | --- | --- |
| `esp32dev`（默认） | `espidf`（ESP-IDF 6.1.1） | `src/idf_main.c` | 本机已装，默认构建不需要联网 |
| `esp32dev-arduino` | `arduino` | `src/arduino_main.cpp` | 需先联网安装 Arduino 框架（约 1 GB） |

## 构建 / 烧录 / 监视（普通 PowerShell；kit 在 `mcu-terminal` 目录）

ESP-IDF 工程必须放在纯 ASCII 路径构建（kit 路径含中文，CMake 会写出 GBK `build.ninja`，PlatformIO 按 UTF-8 读会报 `UnicodeDecodeError`）。先复制一次，之后 build/flash/monitor 都加 `-Project`：

```powershell
# 在 kit 根目录（mcu-terminal\）执行
Copy-Item -Recurse examples\esp32-blink C:\mcu\esp32-blink
.\mcu.cmd build   -Target esp32 -Project C:\mcu\esp32-blink                        # 默认 ESP-IDF
.\mcu.cmd flash   -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink
.\mcu.cmd monitor -Target esp32 -Port COM7 -Project C:\mcu\esp32-blink -Baud 115200
# 可选（未验证）：Arduino env，首次需联网装框架
.\mcu.cmd build   -Target esp32 -Project C:\mcu\esp32-blink -Env esp32dev-arduino

# 直接烧预生成的合并镜像（不需要重新构建）
.\mcu.cmd flash   -Target esp32 -Port COM7 -Method esptool -Firmware examples\esp32-blink\merged-idf.bin -Address 0x0
```

等价原生命令（在 `C:\mcu\esp32-blink` 内）：`python -m platformio run`、`python -m platformio run -e esp32dev-arduino`、`python -m platformio run -t upload --upload-port COM7`、`python -m platformio device monitor -p COM7 -b 115200`。

> **验证状态（2026-12-20）**：ESP-IDF 构建、PlatformIO 上传、esptool 合并镜像直刷、串口输出、交互式 monitor 已在普通 PowerShell + 本机 ESP32（COM7，ESP32-D0WD-V3）上验证通过；详见 [../../docs/evidence/esp32-normal-terminal-verification.md](../../docs/evidence/esp32-normal-terminal-verification.md)。Arduino env 未验证。`merge-bin` 生成的 `merged-idf.bin`（213488 B）已放在本目录。
>
> DSH workspace-write 沙箱内 ESP-IDF 的 CMake/Ninja 仍会卡住；构建请在普通 PowerShell 窗口执行。`mcu.ps1` 会在 DSH 沙箱或中文路径下快速拦截 ESP-IDF 构建并给出提示。

## 实测串口输出（115200 8N1）

```text
ESP-IDF blink: LED on GPIO2, serial 115200 8N1
target=esp32, cores=2
LED ON
LED OFF
```

Arduino env 首行是 `ESP32 Arduino blink: LED on GPIO2, serial 115200 8N1`。板载 LED 多数在 GPIO2（高电平点亮）；若板子不同，以串口 `LED ON/OFF` 为准。
