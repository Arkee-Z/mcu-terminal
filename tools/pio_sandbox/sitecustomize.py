"""PlatformIO sandbox compatibility layer.

mcu.ps1 adds this directory to PYTHONPATH ONLY when the normal PlatformIO core
directory (~/.platformio) cannot be written, for example when commands run
inside the DSH workspace-write sandbox. PlatformIO otherwise fails while
creating platforms.lock / package lock files there.

Important: PLATFORMIO_CORE_DIR is deliberately NOT redirected when ~/.platformio
exists. The ESP-IDF builder looks for its Python virtual environment at
<core_dir>/penv/.espidf-<version>; keeping the core dir at ~/.platformio lets
ESP-IDF builds reuse the already-prepared venv instead of trying (and failing
under the sandbox) to create a new one.

Only writable state is redirected into <kit>/.pio-state, the already-installed
platforms/packages are reused read-only, and the package lock methods become
no-ops because their lock files live in the read-only core directory.

This file never edits installed packages and is a no-op in normal terminals
(where mcu.ps1 does not add it to PYTHONPATH).
"""
import os
from pathlib import Path

_kit = Path(__file__).resolve().parents[2]
_home = Path.home() / ".platformio"
_state = _kit / ".pio-state"

# Writable caches always go to the workspace.
os.environ.setdefault("PLATFORMIO_CACHE_DIR", str(_state / "cache"))

if _home.is_dir():
    # Reuse the real core dir (and its ESP-IDF venv); its platforms/packages
    # are read-only but only need reading for an existing toolchain.
    os.environ.setdefault("PLATFORMIO_PLATFORMS_DIR", str(_home / "platforms"))
    os.environ.setdefault("PLATFORMIO_PACKAGES_DIR", str(_home / "packages"))
else:
    # No installed core to reuse: use the workspace for everything.
    os.environ.setdefault("PLATFORMIO_CORE_DIR", str(_state / "core"))
    os.environ.setdefault("PLATFORMIO_PLATFORMS_DIR", str(_state / "platforms"))
    os.environ.setdefault("PLATFORMIO_PACKAGES_DIR", str(_state / "packages"))

try:
    import platformio.package.lockfile as _lockfile

    _lockfile.LockFile._lock = lambda self: True
    _lockfile.LockFile._unlock = lambda self: None
except Exception:
    # Never break unrelated Python startup; PlatformIO will report its own errors.
    pass
