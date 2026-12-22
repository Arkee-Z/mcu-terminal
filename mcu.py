#!/usr/bin/env python3
"""Cross-platform MCU Terminal Kit CLI.

Runs on Windows, Linux and macOS with Python 3. It wraps PlatformIO for
build/upload/monitor, and adds portable helpers for direct flashing and the
NUCLEO-F030R8 probe-selection workflow. The original mcu.ps1/mcu.cmd remain
available on Windows.
"""

from __future__ import annotations

import argparse
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

KIT_ROOT = Path(__file__).resolve().parent
TOOLS_DIR = KIT_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import mcu_lib as lib  # noqa: E402

_sandbox_active: Optional[bool] = None


class CliError(Exception):
    pass


def fail(message: str) -> None:
    raise CliError(message)


def ensure_sandbox() -> bool:
    global _sandbox_active
    if _sandbox_active is None:
        _sandbox_active = lib.configure_platformio_sandbox()
    return _sandbox_active


def pio_command() -> list[str]:
    pio = shutil.which("pio")
    if pio:
        return [pio]
    return [sys.executable, "-m", "platformio"]


def run(cmd: list[str], cwd: Optional[Path] = None) -> int:
    try:
        return subprocess.call(cmd, cwd=str(cwd) if cwd else None)
    except OSError as exc:
        fail(f"failed to run {cmd[0]}: {exc}")
        return 1


def run_capture(cmd: list[str]) -> tuple[int, str]:
    return lib.run_capture(cmd)


def target_dir(target: Optional[str], project: Optional[str]) -> Path:
    if not target:
        fail("missing -Target esp32|stm32")
    if target not in ("esp32", "stm32"):
        fail("-Target must be esp32 or stm32")
    if project:
        path = Path(project).expanduser().resolve()
        if not path.is_dir():
            fail(f"project directory not found: {path}")
        return path
    path = KIT_ROOT / "examples" / f"{target}-blink"
    if not (path / "platformio.ini").is_file():
        fail(f"example project not found: {path}; use -Project <dir>")
    return path


def resolve_project(target: Optional[str], args) -> tuple[Path, dict, Optional[str]]:
    project = target_dir(target, args.project)
    sections = lib.read_ini_sections(project)
    env = lib.choose_env(sections, args.env)
    return project, sections, env


def assert_windows_espidf_path(project: Path, sections: dict, env: Optional[str]) -> None:
    if os.name != "nt":
        return
    if not lib.uses_espidf(sections, env):
        return
    if not any(ord(ch) > 127 for ch in str(project)):
        return
    leaf = project.name
    ascii_dir = Path("C:/mcu") / leaf
    fail(
        "ESP-IDF build path contains non-ASCII characters: "
        f"{project}\n"
        "On Windows, CMake writes build.ninja in the ANSI code page while PlatformIO "
        "reads it as UTF-8. Copy the project to an ASCII-only path and use -Project:\n"
        f'  Copy-Item -Recurse "{project}" "{ascii_dir}"\n'
        f'  python mcu.py build -Target esp32 -Project "{ascii_dir}"'
    )


def assert_espidf_sandbox(sections: dict, env: Optional[str], allow_sandbox: bool) -> None:
    if os.name != "nt" or allow_sandbox:
        return
    if not lib.uses_espidf(sections, env):
        return
    if ensure_sandbox():
        fail(
            "ESP-IDF builds use CMake/Ninja. In a restricted Windows sandbox, ninja "
            "cannot spawn cmd.exe and the build stalls at 'Reading CMake configuration...'. "
            "Run this command in a normal terminal outside the sandbox, or pass "
            "-AllowSandbox to try anyway."
        )


def show_help() -> None:
    print(
        """MCU Terminal Kit - cross-platform CLI (Python 3)

Usage:
  python mcu.py help
  python mcu.py doctor
  python mcu.py detect
  python mcu.py build   -Target esp32|stm32 [-Project <dir>] [-Env <name>] [-AllowSandbox]
  python mcu.py flash   -Target esp32|stm32 [-Port <port>] [-Project <dir>] [-Env <name>]
                        [-Method pio|esptool|openocd|pyocd] [-Firmware <file>]
                        [-Address <hex>] [-Mcu <target>] [-Probe <serial>] [-AllowSandbox]
  python mcu.py monitor -Target esp32|stm32 [-Port <port>] [-Project <dir>] [-Env <name>] [-Baud 115200]
  python mcu.py clean   -Target esp32|stm32 [-Project <dir>] [-Env <name>]

On Linux/macOS, use `python3 mcu.py ...` or `./mcu.sh ...`; on Windows you can
also keep using the original `mcu.cmd` / `mcu.ps1` commands.

Examples:
  python mcu.py build -Target stm32
  python mcu.py flash -Target stm32                     # ST-Link/OpenOCD via PlatformIO
  python mcu.py monitor -Target stm32 -Port /dev/ttyUSB0
  python mcu.py flash -Target stm32 -Project examples/stm32f030r8-blink
  python mcu.py flash -Target stm32 -Project examples/stm32-blink -Env f103-serial -Port COM9
  python mcu.py build -Target esp32 -Project C:/mcu/esp32-blink -Env esp32dev-arduino
  python mcu.py flash -Target esp32 -Port COM7 -Project C:/mcu/esp32-blink -Env esp32dev-arduino
  python mcu.py flash -Target esp32 -Port COM7 -Method esptool -Firmware merged.bin -Address 0x0

Notes:
  - Ports are pyserial names: COM7 on Windows, /dev/ttyUSB0 or /dev/ttyACM0 on
    Linux, /dev/cu.* on macOS. `detect` lists them.
  - For NUCLEO-F030R8, `flash` builds with PlatformIO and then uses the portable
    OpenOCD helper with ST-Link probe selection (the Windows-only PowerShell
    upload_command in its platformio.ini is bypassed).
  - ESP-IDF builds on Windows still need an ASCII-only project path and a normal
    terminal (CMake/Ninja); Arduino envs use SCons and do not have that limit.
  - `-Firmware` is for direct flashing; for STM32 it defaults to OpenOCD and for
    ESP32 to esptool. Do not use pyOCD for F103 full-image restore.
  - The original Windows wrappers mcu.cmd/mcu.ps1 are unchanged.
"""
    )


def cmd_doctor(args) -> int:
    ensure_sandbox()
    print("==> MCU Terminal Kit doctor")
    print(f"  Kit root   : {KIT_ROOT}")
    print(f"  OS         : {platform.system()} {platform.release()} ({platform.machine()})")
    print(f"  Python     : {sys.version.split()[0]} [{sys.executable}]")

    core_missing = False
    pio = shutil.which("pio")
    pio_cmd = [pio] if pio else [sys.executable, "-m", "platformio"]
    code, out = run_capture(pio_cmd + ["--version"])
    if code == 0 and out.strip():
        print(f"  PlatformIO : OK  ({out.strip().splitlines()[0]})")
    else:
        print("  PlatformIO : MISSING  (python -m pip install -U platformio)")
        core_missing = True

    code, out = run_capture([sys.executable, "-m", "esptool", "version"])
    if code == 0 and out.strip():
        print(f"  esptool    : OK  ({out.strip().splitlines()[0]})")
    else:
        print("  esptool    : missing  (python -m pip install -U esptool) - optional direct ESP32 flash")

    code, out = run_capture([sys.executable, str(TOOLS_DIR / "pyocd_shim.py"), "--version"])
    if code == 0 and out.strip():
        print(f"  pyOCD      : OK  ({out.strip().splitlines()[0]}) [via tools/pyocd_shim.py]")
    else:
        print("  pyOCD      : missing  (python -m pip install pyocd) - optional SWD reads/fallback")

    try:
        import serial  # noqa: F401

        print("  pyserial   : OK")
    except ImportError:
        print("  pyserial   : missing  (python -m pip install pyserial) - required by detect/monitor")

    openocd = lib.find_openocd()
    if openocd:
        print(f"  OpenOCD    : OK  ({openocd.exe})")
    else:
        print("  OpenOCD    : missing  (ships with PlatformIO tool-openocd after an STM32 build)")

    print("  Examples   :")
    for name in ("esp32-blink", "stm32-blink", "stm32f030r8-blink"):
        ini = KIT_ROOT / "examples" / name / "platformio.ini"
        print(f"    {name:<20} {'present' if ini.is_file() else 'MISSING'}")

    print("")
    show_ports_and_probes(quiet=True)

    if core_missing:
        print("Result: core tool missing (PlatformIO). See docs/troubleshooting.md.")
        return 1
    print("Result: core tools are ready.")
    return 0


def _is_virtual_serial_port(port: dict) -> bool:
    """Return True for virtual/Bluetooth ports that are not USB-UART adapters.

    macOS exposes many non-USB devices under /dev/cu.* (for example
    cu.debug-console, Bluetooth ports and even some audio devices) with
    hwid == "n/a"; listing those as serial targets is confusing and misleading.
    Real USB-UART bridges expose a USB VID:PID in hwid.
    """
    hwid = str(port.get("hwid") or "").strip()
    desc = str(port.get("description") or "").strip()
    device = str(port.get("device") or "")
    if not hwid or hwid.lower() in ("n/a", "unknown"):
        return True
    if "BTHENUM" in hwid.upper():
        return True
    if "bluetooth" in desc.lower() or "蓝牙" in desc:
        return True
    if re.match(r"^/dev/ttyS\d+$", device):
        return True
    return False


def show_ports_and_probes(quiet: bool = False) -> None:
    # On macOS an unconfigured ST-Link V2-1 hides both its VCP and probe.
    lib.ensure_macos_stlink_usb_configuration()
    print("==> Serial ports (USB/UART)")
    try:
        ports = lib.serial_ports()
    except ImportError:
        print("  pyserial is missing; install with: python -m pip install pyserial")
        ports = []
    if not ports:
        print("  No serial ports reported.")
    else:
        usb = [p for p in ports if not _is_virtual_serial_port(p)]
        skipped = [p for p in ports if _is_virtual_serial_port(p)]
        if not usb:
            print("  No USB/UART serial ports found.")
        for port in usb:
            print(f"  {port['device']:<24} {port.get('description', '')}")
            if not quiet:
                print(f"               {lib.port_hint(port)}")
        if skipped:
            print("  Skipped Bluetooth/virtual ports: " + ", ".join(p["device"] for p in skipped))

    print("")
    print("==> Debug probes (pyOCD)")
    code, out = lib.pyocd_list()
    if code != 0:
        print("  pyOCD probe list failed:")
        for line in out.splitlines()[:4]:
            print(f"    {line}")
    else:
        lines = [line for line in out.splitlines() if line.strip()]
        if not lines or "No available debug probes" in out:
            print("  No debug probes found (pyOCD).")
        else:
            for line in lines:
                print(f"  {line}")
    if not quiet:
        print("")
        print("  ESP32 flash needs a serial port (-Port); STM32 ST-Link flash needs no port.")


def cmd_detect(args) -> int:
    show_ports_and_probes()
    return 0


def cmd_build(args) -> int:
    ensure_sandbox()
    project, sections, env = resolve_project(args.target, args)
    assert_windows_espidf_path(project, sections, env)
    assert_espidf_sandbox(sections, env, args.allow_sandbox)
    cmd = pio_command() + ["run", "-d", str(project)]
    if args.env:
        cmd += ["-e", args.env]
    print(f"==> Building {args.target}: {project}")
    return run(cmd)


def cmd_clean(args) -> int:
    ensure_sandbox()
    project, _sections, _env = resolve_project(args.target, args)
    cmd = pio_command() + ["run", "-d", str(project), "-t", "clean"]
    if args.env:
        cmd += ["-e", args.env]
    print(f"==> Cleaning {args.target}: {project}")
    return run(cmd)


def cmd_monitor(args) -> int:
    ensure_sandbox()
    lib.ensure_macos_stlink_usb_configuration()
    project, _sections, _env = resolve_project(args.target, args)
    cmd = pio_command() + ["device", "monitor", "-d", str(project), "-b", str(args.baud)]
    if args.env:
        cmd += ["-e", args.env]
    if args.port:
        cmd += ["-p", args.port]
    if args.target == "stm32" and not args.port:
        print(
            "NOTE: STM32 monitor: F103 uses an external USB-UART; NUCLEO-F030R8 uses its onboard "
            "ST-Link VCP. Use -Port (e.g. COM8 or /dev/ttyACM0)."
        )
    print(f"==> Monitoring {args.target} (baud {args.baud}); press Ctrl+C to stop")
    return run(cmd)


def _firmware_from_build(project: Path, env: Optional[str]) -> tuple[Path, str]:
    if not env:
        fail("cannot determine a PlatformIO env; use -Env <name> or -Firmware <file>")
    fw = project / ".pio" / "build" / env / "firmware.elf"
    if not fw.is_file():
        fail(f"built firmware not found: {fw}. Run build first, or pass -Firmware.")
    return fw, ".elf"


def _validate_firmware(args, project: Path, sections: dict, env: Optional[str]) -> tuple[Path, str]:
    if args.firmware:
        fw = Path(args.firmware).expanduser().resolve()
        if not fw.is_file():
            fail(f"firmware file not found: {args.firmware}")
        ext = fw.suffix.lower()
        if ext not in (".bin", ".elf", ".hex"):
            fail("STM32 -Firmware must be a .bin, .elf or .hex file.")
        return fw, ext
    return _firmware_from_build(project, env)


def cmd_flash(args) -> int:
    ensure_sandbox()
    lib.ensure_macos_stlink_usb_configuration()
    project, sections, env = resolve_project(args.target, args)
    if not args.method:
        args.method = ("esptool" if args.target == "esp32" else "openocd") if args.firmware else "pio"
    method = args.method.lower()
    if args.target == "esp32" and method not in ("pio", "esptool"):
        fail("ESP32 supports -Method pio or esptool.")
    if args.target == "stm32" and method not in ("pio", "openocd", "pyocd"):
        fail("STM32 supports -Method pio, openocd or pyocd.")

    f030 = args.target == "stm32" and lib.is_f030_project(project, sections, env)
    protocol = lib.env_values(sections, env).get("upload_protocol", "").lower()

    if method == "pio":
        if args.firmware:
            fail(
                "-Firmware is only used with a direct backend: -Method esptool (ESP32), "
                "-Method openocd (STM32, default), or -Method pyocd (STM32). "
                "Omit -Firmware to flash the built project."
            )
        assert_windows_espidf_path(project, sections, env)
        assert_espidf_sandbox(sections, env, args.allow_sandbox)

        if f030:
            if args.target == "stm32" and not env:
                fail("cannot determine the NUCLEO-F030R8 PlatformIO env; use -Env nucleo_f030r8")
            cmd = pio_command() + ["run", "-d", str(project), "-e", env]
            print(f"==> Building NUCLEO-F030R8: {project}")
            code = run(cmd)
            if code != 0:
                return code
            print("==> Flashing NUCLEO-F030R8 with the portable OpenOCD helper")
            return lib.flash_f030(project, env, probe=args.probe)

        if protocol == "serial" and not args.port:
            fail(f"the selected env uses serial upload; pass -Port (e.g. COM9 or /dev/ttyUSB0).")

        cmd = pio_command() + ["run", "-d", str(project), "-t", "upload"]
        if args.env:
            cmd += ["-e", args.env]
        if args.port:
            cmd += ["--upload-port", args.port]
        print(f"==> Flashing {args.target} with PlatformIO: {project}")
        if args.target == "esp32" and not args.port:
            print("NOTE: no -Port given; PlatformIO will try to auto-detect the ESP32 serial port.")
        return run(cmd)

    if method == "esptool":
        if args.target != "esp32":
            fail("esptool is only used for ESP32.")
        if not args.port:
            fail("ESP32 esptool flashing requires -Port (e.g. COM7 or /dev/ttyUSB0).")
        if not args.firmware:
            fail("ESP32 esptool flashing requires -Firmware <merged.bin>.")
        fw = Path(args.firmware).expanduser().resolve()
        if not fw.is_file():
            fail(f"firmware file not found: {args.firmware}")
        address = args.address or "0x0"
        if not args.address:
            print(
                "NOTE: no -Address given; using 0x0. That is only correct for a merged image "
                "(bootloader + partitions + app). A standalone app firmware.bin usually belongs at 0x10000."
            )
        cmd = [
            sys.executable,
            "-m",
            "esptool",
            "--chip",
            "esp32",
            "--port",
            args.port,
            "--baud",
            "921600",
            "write-flash",
            address,
            str(fw),
        ]
        print(f"==> Flashing {fw} to ESP32 at {address} on {args.port} (esptool)")
        return run(cmd)

    if f030:
        fail(
            "NUCLEO-F030R8 direct openocd/pyocd flashing is not supported by this CLI; "
            "use default -Method pio (portable helper) or the explicit OpenOCD restore command."
        )

    # STM32 direct flashing
    if args.firmware:
        if not Path(args.firmware).expanduser().exists():
            fail(f"firmware file not found: {args.firmware}")
    fw, ext = _validate_firmware(args, project, sections, env)

    if method == "openocd":
        if re.search(r"[{}\r\n]", str(fw)):
            fail("OpenOCD cannot safely flash a path containing braces or newlines.")
        openocd = lib.find_openocd()
        if not openocd:
            fail("OpenOCD not found. It ships with PlatformIO (tool-openocd) or can be installed on PATH.")
        if ext == ".bin" and not args.address:
            args.address = "0x08000000"
        fw_ocd = fw.resolve().as_posix()
        cmd = openocd.base_args() + [
            "-f",
            "interface/stlink.cfg",
            "-c",
            "transport select swd",
            "-f",
            "target/stm32f1x.cfg",
            "-c",
            "reset_config none",
        ]
        if ext == ".bin":
            program = f"program {{{fw_ocd}}} {args.address or '0x08000000'} verify reset exit"
        else:
            program = f"program {{{fw_ocd}}} verify reset exit"
        cmd += ["-c", program]
        print(f"==> Flashing {fw} to STM32 with OpenOCD/ST-Link (full-image safe)")
        return run(cmd)

    # pyOCD fallback: useful for small ELF/read work, not for 64KB full-image restore.
    print(
        "NOTE: pyOCD stm32f103rc models 256KB/2KB pages; this 64KB board has 1KB pages. "
        "Use PlatformIO or -Method openocd for full images/restore; pyOCD is for reads and small ELF convenience."
    )
    mcu_name = args.mcu or "stm32f103rc"
    shim = TOOLS_DIR / "pyocd_shim.py"
    py_args = [sys.executable, str(shim), "flash", "-W", "-t", mcu_name]
    if ext == ".bin":
        if not args.address:
            args.address = "0x08000000"
        py_args += ["-a", args.address]
    py_args.append(str(fw))
    print(f"==> Flashing {fw} to STM32 ({mcu_name}) with pyOCD")
    code = run(py_args)
    if code == 0:
        reset_args = [sys.executable, str(shim), "reset", "-t", mcu_name]
        run(reset_args)
    return code


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mcu.py",
        description="Cross-platform ESP32/STM32 terminal workflow (PlatformIO + esptool/OpenOCD).",
        add_help=True,
    )
    parser.add_argument("command", nargs="?", default="help", choices=["help", "doctor", "detect", "build", "flash", "monitor", "clean"])
    parser.add_argument("-Target", "--target", dest="target", choices=["esp32", "stm32"])
    parser.add_argument("-Port", "--port", dest="port")
    parser.add_argument("-Project", "--project", dest="project")
    parser.add_argument("-Env", "--env", dest="env")
    parser.add_argument("-Baud", "--baud", dest="baud", type=int, default=115200)
    parser.add_argument("-Method", "--method", dest="method")
    parser.add_argument("-Firmware", "--firmware", dest="firmware")
    parser.add_argument("-Address", "--address", dest="address")
    parser.add_argument("-Mcu", "--mcu", dest="mcu")
    parser.add_argument("-Probe", "--probe", dest="probe")
    parser.add_argument("-AllowSandbox", "--allow-sandbox", dest="allow_sandbox", action="store_true")
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    command = args.command
    try:
        if command == "help":
            show_help()
            return 0
        if command == "doctor":
            return cmd_doctor(args)
        if command == "detect":
            return cmd_detect(args)
        if command == "build":
            return cmd_build(args)
        if command == "clean":
            return cmd_clean(args)
        if command == "monitor":
            return cmd_monitor(args)
        if command == "flash":
            return cmd_flash(args)
        fail(f"unknown command: {command}")
        return 1
    except CliError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
