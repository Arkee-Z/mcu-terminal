#!/usr/bin/env python3
"""Cross-platform toolchain installer for MCU Terminal Kit.

Installs the Python packages and PlatformIO platforms/toolchains/frameworks
needed by the examples. It does not modify the current mcu.ps1/mcu.cmd flow
and does not install OS USB drivers (printed as post-install notes instead).

Typical use:
  python install_toolchain.py
  python install_toolchain.py --skip-arduino
  python install_toolchain.py --dry-run
  ./install-toolchain.sh            # on Linux/macOS
  install-toolchain.cmd             # on Windows
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import platform
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Optional

KIT_ROOT = Path(__file__).resolve().parent
MIN_PYTHON = (3, 9)

PYTHON_PACKAGES = [
    # (import name, pip package, description)
    ("platformio", "platformio", "PlatformIO Core"),
    ("serial", "pyserial", "serial-port discovery for mcu.py detect"),
    ("esptool", "esptool", "ESP32 direct/merged-image flashing"),
    ("pyocd", "pyocd", "debug-probe list and optional SWD fallback"),
]

PROJECT_ENVS = [
    ("examples/esp32-blink", "esp32dev"),
    ("examples/esp32-blink", "esp32dev-arduino"),
    ("examples/stm32-blink", "bluepill_f103c8"),
    ("examples/stm32-blink", "f103-serial"),
    ("examples/stm32f030r8-blink", "nucleo_f030r8"),
]


def display_cmd(cmd: list[str]) -> str:
    if os.name == "nt":
        return subprocess.list2cmdline(cmd)
    return shlex.join(cmd)


def run(cmd: list[str], dry_run: bool = False, cwd: Optional[Path] = None) -> int:
    print(f"$ {display_cmd(cmd)}", flush=True)
    if dry_run:
        return 0
    try:
        return subprocess.call(cmd, cwd=str(cwd) if cwd else None)
    except OSError as exc:
        print(f"ERROR: cannot run {cmd[0]}: {exc}", file=sys.stderr)
        return 1


def run_capture(cmd: list[str]) -> tuple[int, str]:
    try:
        proc = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        return proc.returncode, proc.stdout or ""
    except OSError as exc:
        return 1, str(exc)


def module_available(import_name: str, dry_run: bool = False) -> bool:
    if dry_run:
        return importlib.util.find_spec(import_name) is not None
    code, _out = run_capture([sys.executable, "-c", f"import {import_name}"])
    return code == 0


def ensure_pip(dry_run: bool) -> bool:
    if run_capture([sys.executable, "-m", "pip", "--version"])[0] == 0:
        return True
    print("pip is not available; trying 'python -m ensurepip --upgrade' ...", flush=True)
    run([sys.executable, "-m", "ensurepip", "--upgrade"], dry_run=dry_run)
    if dry_run:
        return True
    if run_capture([sys.executable, "-m", "pip", "--version"])[0] == 0:
        return True
    print(
        "ERROR: pip is unavailable for this Python.\n"
        "  - Debian/Ubuntu: sudo apt install python3-pip python3-venv\n"
        "  - Fedora:        sudo dnf install python3-pip\n"
        "  - macOS:         install Python 3 from python.org or run 'python3 -m ensurepip'\n"
        "  - Windows:       reinstall Python 3 from python.org with pip enabled",
        file=sys.stderr,
    )
    return False


def pip_install_command(packages: list[str], user: bool, upgrade: bool) -> list[str]:
    cmd = [sys.executable, "-m", "pip", "install"]
    if user:
        cmd.append("--user")
    if upgrade:
        cmd.append("--upgrade")
    cmd += packages
    return cmd


def install_python_packages(args) -> bool:
    print("\n==> Python packages")
    if args.skip_pip:
        missing = [pkg for mod, pkg, desc in PYTHON_PACKAGES if not module_available(mod)]
        if missing:
            print("Skipping pip as requested; still missing: " + ", ".join(missing))
            if "platformio" in missing:
                print("ERROR: PlatformIO is required for platform toolchain installation.")
                return False
        else:
            print("Skipping pip as requested; all Python packages are already present.")
        return True

    missing = [pkg for mod, pkg, _desc in PYTHON_PACKAGES if not module_available(mod)]
    if args.upgrade:
        packages = [pkg for _mod, pkg, _desc in PYTHON_PACKAGES]
    else:
        packages = missing

    if not packages:
        print("All Python packages are already installed ("
              + ", ".join(pkg for _mod, pkg, _desc in PYTHON_PACKAGES)
              + "). Use --upgrade to update them.")
        return True

    if not ensure_pip(args.dry_run):
        return False
    print("Installing: " + ", ".join(packages), flush=True)
    code = run(pip_install_command(packages, user=args.user, upgrade=args.upgrade), dry_run=args.dry_run)
    if code != 0:
        print(
            "ERROR: pip install failed.\n"
            "  If this is a system-managed Python (PEP 668) or a permission error:\n"
            "    - create and activate a virtual environment, or\n"
            "    - rerun with --user (for per-user installs), or\n"
            "    - ask an administrator to install the packages.\n"
            "  Do not use --break-system-packages unless you understand the risk.",
            file=sys.stderr,
        )
        return False
    if not args.dry_run:
        still = [pkg for mod, pkg, _desc in PYTHON_PACKAGES if not module_available(mod) and pkg in packages]
        if still:
            print("ERROR: still missing after pip install: " + ", ".join(still), file=sys.stderr)
            return False
    return True


def pio_env_install(project: Path, env: str, dry_run: bool) -> int:
    return run(
        [
            sys.executable,
            "-m",
            "platformio",
            "pkg",
            "install",
            "-d",
            str(project),
            "-e",
            env,
        ],
        dry_run=dry_run,
    )


def install_platform_toolchains(args) -> bool:
    print("\n==> PlatformIO platforms / frameworks / toolchains")
    if args.skip_platforms:
        print("Skipping PlatformIO package installation as requested.")
        return True

    if not args.dry_run:
        code, out = run_capture([sys.executable, "-m", "platformio", "--version"])
        if code != 0:
            print("ERROR: PlatformIO is not importable by this Python; cannot install platform packages.")
            print(out.strip())
            return False

    for rel, env in PROJECT_ENVS:
        if args.skip_arduino and env == "esp32dev-arduino":
            print(f"Skipping {rel} :: {env} (--skip-arduino).")
            continue
        project = KIT_ROOT / rel
        if not project.is_dir():
            print(f"WARNING: example not found, skipped: {project}", file=sys.stderr)
            continue
        print(f"\n--- {rel} :: {env} ---", flush=True)
        if env == "esp32dev-arduino":
            print(
                "NOTE: ESP32 Arduino env may also download PlatformIO's "
                "toolchain-riscv32-esp (~933 MB) even though esp32dev is Xtensa. "
                "Use --skip-arduino to avoid that download.",
                flush=True,
            )
        code = pio_env_install(project, env, args.dry_run)
        if code != 0:
            print(f"ERROR: platform package installation failed for {rel} :: {env}.", file=sys.stderr)
            if env == "esp32dev-arduino":
                print("  You can retry with: python install_toolchain.py --skip-arduino", file=sys.stderr)
            return False
    return True


def verify_install(args) -> bool:
    if args.no_verify or args.dry_run:
        return True
    print("\n==> Verifying with mcu.py doctor")
    return run([sys.executable, str(KIT_ROOT / "mcu.py"), "doctor"]) == 0


def print_post_install_notes() -> None:
    system = platform.system()
    print("\n==> Next steps")
    print("  Windows:  python mcu.py doctor")
    print("  Linux:    ./mcu.sh doctor")
    print("  macOS:    ./mcu.sh doctor")
    print("  Then:     python mcu.py detect    (or ./mcu.sh detect)")
    print("            python mcu.py build -Target stm32")
    print("            python mcu.py flash -Target stm32 -Project examples/stm32f030r8-blink")
    print("  Existing Windows commands (mcu.cmd / mcu.ps1) still work.")

    print("\n==> USB driver / permission notes (not installed by this script)")
    if system == "Windows":
        print("  - CP210x (ESP32):  Silicon Labs CP210x VCP driver")
        print("  - CH340 (F103):    WCH CH341SER driver")
        print("  - ST-Link:         ST-Link driver / WinUSB for pyOCD; confirm with 'python tools\\pyocd_shim.py list'")
        print("  - Ports are COMx; see 'python mcu.py detect'.")
    elif system == "Linux":
        print("  - Serial:          add your user to dialout (then log out/in):")
        print("                       sudo usermod -aG dialout \"$USER\"")
        print("  - ST-Link/pyOCD:   install udev rules from your OpenOCD/pyOCD distribution")
        print("  - Ports:           /dev/ttyUSB0, /dev/ttyACM0, ...")
    elif system == "Darwin":
        print("  - Ports:           /dev/cu.usbserial-*, /dev/cu.wchusbserial*, /dev/cu.usbmodem*")
        print("  - CP210x/CH340:    install the vendor driver if the board does not appear")
        print("  - ST-Link:         usually works through the OS/libusb; verify with pyOCD")
    else:
        print("  - Use the serial port name shown by mcu.py detect.")
    print("  - Driver details: docs/troubleshooting.md and docs/cross-platform.md")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Install the MCU Terminal Kit toolchain (Windows/Linux/macOS).")
    parser.add_argument("--dry-run", action="store_true", help="print commands without changing the machine")
    parser.add_argument("--skip-pip", action="store_true", help="do not install Python packages")
    parser.add_argument("--skip-platforms", action="store_true", help="do not install PlatformIO platforms/frameworks/toolchains")
    parser.add_argument("--skip-arduino", action="store_true", help="skip the ESP32 Arduino env (saves a possible ~1 GB download)")
    parser.add_argument("--user", action="store_true", help="pass --user to pip (per-user installation)")
    parser.add_argument("--upgrade", action="store_true", help="pip install --upgrade all required Python packages")
    parser.add_argument("--no-verify", action="store_true", help="skip the final mcu.py doctor check")
    args = parser.parse_args(argv)

    print("==> MCU Terminal Kit toolchain installer")
    print(f"  Kit root : {KIT_ROOT}")
    print(f"  OS       : {platform.system()} {platform.release()} ({platform.machine()})")
    print(f"  Python   : {sys.version.split()[0]} [{sys.executable}]")

    if sys.version_info < MIN_PYTHON:
        print(
            f"ERROR: Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]}+ is required (found {sys.version.split()[0]}).",
            file=sys.stderr,
        )
        return 1

    if not install_python_packages(args):
        return 1
    if not install_platform_toolchains(args):
        return 1
    if not verify_install(args):
        return 1
    if args.dry_run:
        print("\n==> Dry run completed; no packages were installed.")
    print_post_install_notes()
    return 0


if __name__ == "__main__":
    sys.exit(main())
