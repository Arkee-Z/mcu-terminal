> **历史记录说明**：以下为旧入口时期的调查记录；当前统一入口为 `python mcu.py`（Linux/macOS 为 `python3 mcu.py`）。

# ESP32 task evidence (2026-12-20, session)

> Note: this is a preserved copy of the ESP32 teammate's session notes. Paths under `.tmp-work/` refer to the session scratch directory, which is not part of the deliverable; the key files were copied into this `docs/evidence/` folder. Some statements here (for example "build not verified") describe the state *before* the later normal-terminal verification; the final verified state is in [esp32-normal-terminal-verification.md](esp32-normal-terminal-verification.md), [../esp32.md](../esp32.md) and [../troubleshooting.md](../troubleshooting.md).

## Environment (verified)

- Python 3.15.2, PlatformIO Core 6.2.0 (`pio` not on PATH → `python -m platformio`).
- espressif32 9.0.0; framework-espidf 4.60101.0 (ESP-IDF 6.1.1); toolchain-xtensa-esp-elf 15.2.0+20251204;
  tool-cmake 3.30.2; tool-ninja 1.9.0; tool-esptool 2.50400.0 (esptool 5.4.0); toolchain-esp32ulp 1.23800.240113.
- Global esptool module 5.7.0 (`python -m esptool version`).
- NOT installed: framework-arduinoespressif32, framework-arduinoespressif32-esp32-libs, toolchain-riscv32-esp (home `~/.platformio/packages`).
- No usable ESP32 COM port: `python mcu.py detect` → "No USB/UART serial ports found. Skipped Bluetooth/virtual ports: COM5, COM4, COM6, COM3" (see evidence/detect.txt).

## Project files (written)

- `mcu-terminal/examples/esp32-blink/platformio.ini` — default_envs=esp32dev (espidf); esp32dev-arduino (arduino); monitor 115200; upload 921600.
- `mcu-terminal/examples/esp32-blink/src/idf_main.c` — app_main, GPIO2, printf 115200.
- `mcu-terminal/examples/esp32-blink/src/arduino_main.cpp` — setup/loop, GPIO2, Serial 115200.
- `mcu-terminal/examples/esp32-blink/CMakeLists.txt`, `src/CMakeLists.txt` — ESP-IDF entry (only idf_main.c).
- `mcu-terminal/examples/esp32-blink/README.md`.
- `mcu-terminal/docs/esp32.md`.

Config parse verified (`evidence/project-config.txt`): default_envs = esp32dev; frameworks espidf + arduino; build_src_filter only on Arduino env.

## Build / install attempts (none produced a successful ESP32 build)

1. `python -m platformio run -d .tmp-work/esp32/arduino-probe` (no shim): `PermissionError: ... ~/.platformio/platforms.lock` — home read-only in DSH workspace sandbox. Log: `arduino-probe-build.log`.
2. ESP-IDF probe build with a copied core under `.tmp-work` (Chinese toolchain path): CMake try_compile stalled; process tree cmake → `ninja -v cmTC_...`, ninja idle, no cmd/gcc child. TryCompile `build.ninja` was GBK-invalid UTF-8 (see below). Log: `idf-probe-build.log`.
3. ESP-IDF probe with home packages + workspace platforms: `PermissionError: ~/.platformio/packages.lock`.
4. `python mcu.py build -Target esp32 -Env esp32dev-idf` with early shim (CORE_DIR redirected to `.pio-state/core`): fails in ~3s: `ensurepip ... returned non-zero exit status 1`, `Missing the pip binary!` because IDF venv under `~/.platformio/penv/.espidf-6.1.1` was not reused. Log: `mcu-build-idf.log`.
5. With Lead's updated shim (CORE_DIR=home, cache redirected, lock no-op): build stalls at `Reading CMake configuration...`. Lead's own run: `.tmp-work/lead-idf-build.log` (also stalls there; log last line `Reading CMake configuration...`). My run: `idf-build-reuse-venv.log`.
6. Minimal CMake+Ninja reproduction in ASCII temp dir: `cmake -S <TEMP>\cmake-mini -B ... -G Ninja -DCMAKE_C_COMPILER=<xtensa gcc>` stalls after `-- Detecting C compiler ABI info` (25s timeout). So the stall is not the Chinese path/project/PlatformIO.
7. Ninja black-box tests (`ninja-cases.py`, `ninja-cases2.py`): a minimal `build out.txt` rule using a direct python.exe writer creates `out.txt` but the `ninja` process does not exit within the timeout; `cmd.exe /C` also hangs. (Sandbox/Ninja interaction; direct gcc compile from CMake's ninja did create the try_compile .obj.)
8. Arduino install attempts:
   - `python -m platformio pkg install -d mcu-terminal/examples/esp32-blink -e esp32dev` (core in `.tmp-work/esp32/pio-home`): stalled on `platformio/toolchain-riscv32-esp @ 15.2.0+20251204`; download temp stayed 0 MB. Log: `arduino-pkg-install.log`.
   - Direct requests download of the 60.6 MB framework tarball: `403 Client Error: Forbidden` for `dl.registry.platformio.org/...`. Script: `fetch-arduino.py`; log: `arduino-fw-install.log` was from PlatformIO, not the direct fetch.
   - → No Arduino package was installed. Nothing was installed into `~/.platformio` or global Python in this session.

## UnicodeDecodeError root cause (byte-level verified)

Source: CMake-generated `build.ninja` from the TryCompile dir, preserved at `evidence/trycompile-build.ninja` (5887 bytes).
`evidence/build-ninja-encoding.txt`:

```
valid_utf8: NO -> 'utf-8' codec can't decode byte 0xce in position 1237: invalid continuation byte
non-ascii bytes: ['0xb5', '0xc4', '0xce']
line 36 : cmake_ninja_workdir = C$:/Users/Administrator/OneDrive/ÎÄµµ/.../examples/esp32-blink/.pio/build/...
```

`ÎÄµµ` in Latin-1 = bytes CE C4 B5 B5 = "文档" in GBK/CP936. CMake's Ninja generator writes the Chinese project path in the system ANSI code page; PlatformIO's builder reads `build.ninja` as strict UTF-8 (`builder/frameworks/espidf.py:615`, `extract_linker_script_fragments`), hence the 0xce failure when the project path has Chinese characters. Retrying/deleting the build dir does not change CMake's encoding; reliable fix: build in an ASCII-only path. (The Python exception itself was not triggered end-to-end here because the build stalled earlier in CMake/Ninja; the byte-level cause is confirmed.)

## esptool 5.7.0 CLI verified via --help

- Canonical commands are hyphenated: `write-flash`, `merge-bin`; `write_flash` / `merge_bin` accepted with `WARNING: Deprecated`.
- `write-flash` options include `--flash-mode/-fm`, `--flash-freq/-ff`, `--flash-size/-fs`.
- `merge-bin -o <file> --flash-mode ... --flash-freq ... --flash-size ... <addr> <file> ...`; output `-o` required.
- Global `--chip esp32 --port COMx --baud 921600` go before the command.

## Historical (not this session's evidence)

Task context: a previous ESP-IDF build on this machine succeeded after one UnicodeDecodeError failure; first build ≈ 150.89 s. No log for it was found in this session; not counted as verification.

## Not verified

- End-to-end ESP32 build (blocked by DSH sandbox Ninja/CMake stall in this session).
- Arduino framework build/install (framework absent; network blocked).
- Any flashing / reset / monitor / LED / serial behavior (no ESP32 connected).
- CP2102/CH340 driver installation.
- Merged image generation (command not executed; no build artifacts).
