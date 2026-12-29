"""Run only inside the read-only ARM64 package preflight."""
import json
from pathlib import Path
import runpy
import subprocess
import sys


def probe(package, loader, board):
    if Path("/run/current-system").exists() or Path("/run/dbus/system_bus_socket").exists():
        raise RuntimeError("This probe needs the isolated quick-ylp.py environment")
    binary = package / "bin"
    libraries = [binary / name for name in ("deniald", "denialctl", "denial-portal",
                                           "denial-settings", "denial-polkit-agent")]
    libraries.append(package / "lib/denial/flutter/lib/libflutter_engine.so")
    for file in libraries:
        result = subprocess.run([loader, "--list", file], check=True, text=True,
                                stdout=subprocess.PIPE, timeout=15)
        if "not found" in result.stdout:
            raise RuntimeError(f"Missing dependency for {file.name}")
    code = runpy.run_path(str(binary / "shio-denial"))
    panel = (code["hardware"]() if board else
             {"card": "/dev/null", "connector": "DSI-1", "touch_registered": False})
    for touch in (False, True):
        env = code["session_env"]({}, panel, touch=touch)
        report = code["preflight"](env, panel)
    if not report["version"].startswith("deniald 0.7.6 "):
        raise RuntimeError("Unexpected Denial version")
    report.update(checked_profiles=["desktop", "mobile"], dynamic_loads_checked=len(libraries),
                  board_metadata_checked=board, session_started=False, system_activated=False)
    return report


if __name__ == "__main__":
    print(json.dumps(probe(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3] == "board"),
                     sort_keys=True, indent=2))
