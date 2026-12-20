# stm32-blink

Minimal STM32F103C8T6 ("Blue Pill") blinky using PlatformIO + STM32Cube HAL,
flashed over SWD with an ST-Link V2. PC13 LED (active low) toggles every
500 ms.

- `platformio.ini` — `bluepill_f103c8`, `framework = stm32cube`, `upload_protocol = stlink`
- `src/main.c` — HAL init, GPIOC PC13 push-pull output, 500 ms toggle

```powershell
# from the workspace root
python -m platformio run -d mcu-terminal/examples/stm32-blink
python -m platformio run -d mcu-terminal/examples/stm32-blink -t upload
```

Full Chinese walkthrough, verified evidence and troubleshooting:
[`docs/stm32.md`](../../docs/stm32.md).

> Back up the original flash before overwriting it; see the backup note in
> `docs/stm32.md`.
