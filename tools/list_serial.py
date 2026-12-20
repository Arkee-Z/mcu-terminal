"""Print serial ports as JSON for mcu.ps1 (pure standard library + pyserial)."""
import json
import sys

try:
    from serial.tools import list_ports
except Exception as exc:  # pyserial missing
    print(json.dumps({"error": str(exc)}))
    sys.exit(0)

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

# ensure_ascii keeps the output safe regardless of the Windows console code page.
print(json.dumps(ports, ensure_ascii=True))
