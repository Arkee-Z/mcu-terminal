# stm32-blink

Minimal STM32F103C8T6 ("Blue Pill" class) blink + USART1 serial example using
PlatformIO + STM32Cube HAL. PC13 LED (active low) toggles every 500 ms and
USART1 prints `LED ON` / `LED OFF` at 115200 8N1.

- `platformio.ini`
  - default env `bluepill_f103c8`: `framework = stm32cube`, `upload_protocol = stlink` (SWD / OpenOCD)
  - optional env `f103-serial`: `upload_protocol = serial` (UART bootloader / stm32flash; needs BOOT0 high at reset)
- `src/main.c` — HAL init, PC13 push-pull output, USART1 PA9 (TX) / PA10 (RX),
  500 ms toggle and `LED ON/LED OFF` output. It also points `SCB->VTOR` at flash
  before `HAL_Init()` so interrupts work when the app is started by the UART
  bootloader's GO command.

On this machine an external CH340 USB-UART is connected to PA9/PA10 and appears
as `COM9`. The ST-Link V2 has no virtual COM port.

```powershell
# from the kit root (mcu-terminal)
# default ST-Link route (needs ST-Link + BOOT0=0)
python mcu.py build -Target stm32
python mcu.py flash -Target stm32
python mcu.py monitor -Target stm32 -Port COM9 -Baud 115200

# UART-bootloader route (CH340 on com port, BOOT0 high at reset)
python mcu.py flash -Target stm32 -Env f103-serial -Port COM9
python mcu.py monitor -Target stm32 -Port COM9 -Baud 115200
```

For normal power-on boot, set BOOT0 back to 0 after serial flashing. Full
Chinese walkthrough, evidence and troubleshooting: [`docs/stm32.md`](../../docs/stm32.md).

> Back up the original flash before overwriting it; see the backup note in
> `docs/stm32.md`.
