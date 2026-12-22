"""Shared cross-platform helpers for mcu.py and the STM32 helper scripts.

Only the Python standard library is required here. pyserial is imported lazily
by serial_ports() so that build/flash/doctor can still work without it.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

KIT_ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = KIT_ROOT / "tools"


def tools_dir() -> Path:
    return KIT_ROOT / "tools"


def platformio_core_dir() -> Path:
    configured = os.environ.get("PLATFORMIO_CORE_DIR")
    if configured:
        return Path(configured).expanduser()
    return Path.home() / ".platformio"


def run_capture(cmd, env=None, cwd=None) -> tuple[int, str]:
    """Run a command and capture combined stdout/stderr as text."""
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd) if cwd else None,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        return proc.returncode, proc.stdout or ""
    except OSError as exc:
        return 1, str(exc)


@dataclass
class OpenOcd:
    exe: Path
    scripts: Optional[Path] = None

    def base_args(self) -> list[str]:
        args = [str(self.exe)]
        if self.scripts:
            args += ["-s", str(self.scripts)]
        return args


def find_openocd() -> Optional[OpenOcd]:
    """Locate OpenOCD bundled with PlatformIO, or on PATH."""
    core = platformio_core_dir()
    pkg = core / "packages" / "tool-openocd"
    exe_names = ("openocd.exe", "openocd") if os.name == "nt" else ("openocd", "openocd.exe")
    for name in exe_names:
        exe = pkg / "bin" / name
        if exe.is_file():
            scripts = _first_dir(
                pkg / "openocd" / "scripts",
                pkg / "share" / "openocd" / "scripts",
                pkg / "scripts",
            )
            return OpenOcd(exe=exe, scripts=scripts)

    found = shutil.which("openocd")
    if found:
        exe = Path(found).resolve()
        parent = exe.parent.parent
        scripts = _first_dir(
            parent / "share" / "openocd" / "scripts",
            parent / "openocd" / "scripts",
            Path("/usr/share/openocd/scripts"),
            Path("/usr/local/share/openocd/scripts"),
            Path("/opt/homebrew/share/openocd/scripts"),
            Path("/opt/local/share/openocd/scripts"),
        )
        return OpenOcd(exe=exe, scripts=scripts)
    return None


def _first_dir(*candidates: Path) -> Optional[Path]:
    for candidate in candidates:
        if candidate.is_dir():
            return candidate
    return None


# ST-Link PIDs known to OpenOCD/pyOCD (V2, V2-1, V3 and variants).
_STLINK_PIDS = {
    0x3744,
    0x3748,
    0x374B,
    0x374D,
    0x374E,
    0x374F,
    0x3752,
    0x3753,
    0x3754,
    0x3755,
    0x3757,
}


def ensure_macos_stlink_usb_configuration() -> bool:
    """Best-effort fix for ST-Link probes left unconfigured on macOS.

    Some NUCLEO/ST-Link V2-1 probes enumerate under macOS (visible in ioreg
    with VID:PID 0483:374b) but end up with no active USB configuration:
    /dev/cu.* has no VCP, pyOCD lists no probes, and OpenOCD fails with
    "claim interface failed". Re-selecting configuration 1 after configuration
    0 lets macOS bind the interfaces and the probe becomes usable.

    Only runs on macOS, only for ST-Link VID/PID pairs, and only when the
    device has no active configuration. pyusb is optional (it is installed as
    a pyOCD dependency); failures are ignored.
    """
    if sys.platform != "darwin":
        return False
    try:
        import usb.core  # type: ignore[import-not-found]
    except Exception:
        return False

    try:
        devices = list(usb.core.find(find_all=True))
    except Exception:
        return False

    fixed = False
    for dev in devices:
        try:
            if int(dev.idVendor) != 0x0483 or int(dev.idProduct) not in _STLINK_PIDS:
                continue
            try:
                dev.get_active_configuration()
                continue
            except Exception:
                pass
            try:
                dev.set_configuration(0)
                time.sleep(0.1)
                dev.set_configuration(1)
                # macOS needs a moment to bind the composite interfaces and
                # create /dev/cu.usbmodem* (the VCP) after reconfiguration.
                time.sleep(1.2)
                fixed = True
            except Exception:
                try:
                    dev.reset()
                    time.sleep(1.0)
                    dev.set_configuration(0)
                    time.sleep(0.1)
                    dev.set_configuration(1)
                    time.sleep(1.2)
                    fixed = True
                except Exception:
                    continue
        except Exception:
            continue
    if fixed:
        print("NOTE: macOS ST-Link USB configuration was unset; re-enabled it.", flush=True)
    return fixed


def pyocd_list() -> tuple[int, str]:
    """Run pyOCD through the kit's prettytable compatibility shim."""
    shim = TOOLS_DIR / "pyocd_shim.py"
    if not shim.is_file():
        return 1, f"pyOCD shim not found: {shim}"
    ensure_macos_stlink_usb_configuration()
    return run_capture([sys.executable, str(shim), "list"])


def stlink_serials(text: str) -> list[str]:
    """Extract unique ST-Link serials from `pyocd list` text."""
    result: list[str] = []
    for match in re.finditer(r"STM32\s+STLink\s+([0-9A-Fa-f]{16,})", text):
        serial = match.group(1)
        if serial not in result:
            result.append(serial)
    return result


def _f030_probe_works(openocd: OpenOcd, serial: str) -> bool:
    cmd = openocd.base_args() + [
        "-f",
        "board/st_nucleo_f0.cfg",
        "-c",
        f"adapter serial {serial}",
        "-c",
        "init; shutdown",
    ]
    code, output = run_capture(cmd)
    return code == 0 and "examination succeed" in output.lower()


def flash_f030(project: Path, env: str, probe: Optional[str] = None) -> int:
    """Flash a NUCLEO-F030R8 ELF via OpenOCD with ST-Link auto-selection.

    Mirrors examples/stm32f030r8-blink/tools/flash-stm32f030.ps1 without any
    PowerShell or Windows path dependency.
    """
    elf = project / ".pio" / "build" / env / "firmware.elf"
    if not elf.is_file():
        print(f"ERROR: built firmware not found: {elf}")
        print("Build the project first, or run: python mcu.py flash -Target stm32 -Project <dir>")
        return 1
    return flash_f030_elf(elf, probe=probe)


def flash_f030_elf(elf: Path, probe: Optional[str] = None) -> int:
    """Flash an already-built NUCLEO-F030R8 ELF using OpenOCD/ST-Link."""
    elf = Path(elf)
    if not elf.is_file():
        print(f"ERROR: ELF not found: {elf}")
        return 1

    ensure_macos_stlink_usb_configuration()
    openocd = find_openocd()
    if not openocd:
        print("ERROR: OpenOCD not found (install PlatformIO's tool-openocd, or put openocd on PATH).")
        return 1

    elf_path = elf.resolve().as_posix()
    if re.search(r"[{}\r\n]", elf_path):
        print("ERROR: ELF path contains braces or newlines, which OpenOCD cannot handle safely.")
        return 1

    selected = probe or os.environ.get("MCU_STLINK_SERIAL")
    if selected:
        if not re.fullmatch(r"[0-9A-Za-z]+", selected):
            print("ERROR: ST-Link serial contains unsupported characters.")
            return 1
        if not _f030_probe_works(openocd, selected):
            print(f"ERROR: probe {selected} could not examine the STM32F030 target.")
            return 1
    else:
        code, listing = pyocd_list()
        candidates = stlink_serials(listing) if code == 0 else []
        if not candidates:
            print("ERROR: no ST-Link probes found. Run 'python tools/pyocd_shim.py list' and check connections.")
            return 1
        for candidate in candidates:
            print(f"Trying ST-Link probe {candidate} ...")
            if _f030_probe_works(openocd, candidate):
                selected = candidate
                break
        if not selected:
            print("ERROR: no ST-Link probe could examine the STM32F030 target.")
            print("Pass -Probe <serial> (or set MCU_STLINK_SERIAL).")
            return 1

    print(f"Flashing {elf} with ST-Link {selected} (OpenOCD board/st_nucleo_f0.cfg) ...")
    cmd = openocd.base_args() + [
        "-f",
        "board/st_nucleo_f0.cfg",
        "-c",
        f"adapter serial {selected}",
        "-c",
        f"program {{{elf_path}}} verify reset; shutdown",
    ]
    proc = subprocess.run(cmd)
    if proc.returncode != 0:
        print(f"OpenOCD flash failed with exit code {proc.returncode}.")
    return proc.returncode


def configure_platformio_sandbox() -> bool:
    """Enable tools/pio_sandbox if the normal PlatformIO core is unwritable.

    Returns True when the compatibility layer was enabled. This mirrors
    mcu.ps1's best-effort sandbox fallback and is a no-op in normal terminals.
    """
    core = platformio_core_dir()
    writable = False
    try:
        if not core.exists():
            core.mkdir(parents=True, exist_ok=True)
        probe = core / f".write-probe-{os.getpid()}"
        probe.write_text("ok", encoding="ascii")
        probe.unlink(missing_ok=True)
        writable = True
    except OSError:
        writable = False

    if writable:
        return False

    sandbox_dir = TOOLS_DIR / "pio_sandbox"
    current = os.environ.get("PYTHONPATH", "")
    os.environ["PYTHONPATH"] = str(sandbox_dir) + (os.pathsep + current if current else "")
    print(
        "NOTE: PlatformIO core directory (~/.platformio) is not writable here; "
        "using the kit-local .pio-state fallback and bundled compatibility shim."
    )
    return True


def serial_ports() -> list[dict]:
    from serial.tools import list_ports  # pyserial

    ports = []
    for port in list_ports.comports():
        ports.append(
            {
                "device": port.device,
                "description": port.description or "",
                "hwid": port.hwid or "",
                "vid": port.vid,
                "pid": port.pid,
                "manufacturer": port.manufacturer or "",
                "product": port.product or "",
                "serial_number": port.serial_number or "",
            }
        )
    return ports


def port_hint(port: dict) -> str:
    text = " ".join(
        str(port.get(key) or "")
        for key in ("device", "description", "hwid", "manufacturer", "product")
    ).lower()
    if "cp210" in text or "10c4" in text:
        return "CP210x USB-UART bridge (common on ESP32 and some STM32 boards)."
    if re.search(r"ch34[01]|1a86", text):
        return "CH340/CH341 USB-UART bridge (common on ESP32 and some STM32 boards)."
    if "ft232" in text or "ftdi" in text or "0403" in text:
        return "FTDI USB-UART bridge."
    if "303a" in text or "espressif" in text:
        return "Espressif USB device: likely ESP32."
    if "0483" in text or "st-link" in text or "stlink" in text or "stm32" in text:
        return "ST-Link/ST device (may expose a virtual COM port)."
    return "USB serial device; choose the target explicitly."


# ---- platformio.ini parsing (small, dependency-free subset) ------------------

def read_ini_sections(project: Path) -> dict[str, dict[str, str]]:
    sections: dict[str, dict[str, str]] = {}
    current: Optional[str] = None
    ini = project / "platformio.ini"
    if not ini.is_file():
        return sections
    for raw in ini.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith(";") or line.startswith("#"):
            continue
        match = re.match(r"^\[(.+?)\]\s*$", line)
        if match:
            current = match.group(1).strip()
            sections.setdefault(current, {})
            continue
        if current is not None and "=" in line:
            key, value = line.split("=", 1)
            sections[current][key.strip().lower()] = value.strip()
    return sections


def env_sections(sections: dict[str, dict[str, str]]) -> list[str]:
    return [name[4:].strip() for name in sections if name.startswith("env:")]


def choose_env(sections: dict[str, dict[str, str]], explicit: Optional[str] = None) -> Optional[str]:
    if explicit:
        return explicit
    platform = sections.get("platformio", {})
    default = platform.get("default_envs") or platform.get("default_env")
    if default:
        return default.split(",")[0].strip()
    envs = env_sections(sections)
    return envs[0] if envs else None


def env_values(sections: dict[str, dict[str, str]], env: Optional[str]) -> dict[str, str]:
    if not env:
        return {}
    return sections.get("env:" + env, {})


def frameworks(sections: dict[str, dict[str, str]], env: Optional[str]) -> list[str]:
    value = env_values(sections, env).get("framework", "")
    return [item.strip().lower() for item in value.split(",") if item.strip()]


def uses_espidf(sections: dict[str, dict[str, str]], env: Optional[str]) -> bool:
    return "espidf" in frameworks(sections, env)


def is_f030_project(project: Path, sections: dict[str, dict[str, str]], env: Optional[str]) -> bool:
    board = env_values(sections, env).get("board", "").lower()
    if "nucleo_f030r8" in board or "stm32f030" in board:
        return True
    if "stm32f030" in project.name.lower():
        return True
    for name, values in sections.items():
        if name.startswith("env:") and "stm32f030" in values.get("board", "").lower():
            return True
    return False
