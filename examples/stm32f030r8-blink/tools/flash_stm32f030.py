#!/usr/bin/env python3
"""Cross-platform helper: flash a NUCLEO-F030R8 ELF via OpenOCD/ST-Link.

Usage:
  python flash_stm32f030.py -Elf .pio/build/nucleo_f030r8/firmware.elf
  python flash_stm32f030.py -Elf <file.elf> -Probe <st-link serial>

The original Windows-only PowerShell helper (flash-stm32f030.ps1) and the
PlatformIO upload_command in platformio.ini are left unchanged; `mcu.py`
builds with PlatformIO and then calls this portable helper.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

KIT_ROOT = Path(__file__).resolve().parents[3]
TOOLS_DIR = KIT_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import mcu_lib  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Flash a NUCLEO-F030R8 ELF with ST-Link auto-selection.")
    parser.add_argument("-Elf", "--elf", dest="elf", required=True, help="path to firmware.elf")
    parser.add_argument("-Probe", "--probe", dest="probe", help="ST-Link serial (default: auto-detect, or MCU_STLINK_SERIAL)")
    args = parser.parse_args(argv)
    return mcu_lib.flash_f030_elf(Path(args.elf), probe=args.probe)


if __name__ == "__main__":
    sys.exit(main())
