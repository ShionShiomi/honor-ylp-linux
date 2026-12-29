"""Exercise a built native Denial candidate without opening a graphical session."""
import argparse
import configparser
import json
from pathlib import Path
import runpy
import subprocess
import tempfile


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def check(package, desktops, system):
    binary = package / "bin"
    entries = desktops / "share/wayland-sessions"
    launcher = binary / "shio-denial"
    require((system / "sw/bin/shio-denial").samefile(launcher), "wrong system package")
    require((system / "etc/shio/desktop").read_text().splitlines() ==
            ["gnome", "denial", "denial-touch"], "wrong desktop marker")
    require((entries / "gnome.desktop").is_file(), "GNOME missing in GDM")
    for name, mode in (("denial", "session"), ("denial-touch", "touch")):
        cfg = configparser.ConfigParser(interpolation=None)
        cfg.read(entries / (name + ".desktop"), encoding="utf-8")
        entry = cfg["Desktop Entry"]
        require(entry["Exec"] == f"{launcher} {mode}" and entry["TryExec"] == str(launcher),
                "incorrect GDM entry for " + name)
        require(entry["DesktopNames"] == "Denial", "incorrect desktop identifier")
        if mode == "touch":
            require(entry["Name[zh_CN]"] == "Denial（触控）", "missing localized touch entry")
    for app in ("Settings", "Welcome"):
        path = package / "share/applications" / f"org.denialwm.{app}.desktop"
        require("OnlyShowIn=Denial;" in path.read_text().splitlines(), "Denial app exposed in GNOME")
    units = package / "share/systemd/user"
    for name in ("denial-session.target", "denial-polkit-agent.service", "denial-portal.service"):
        require((system / "etc/systemd/user" / name).samefile(units / name),
                "unregistered Denial user unit " + name)
    require(f"ExecStart={binary}/denial-polkit-agent" in
            (units / "denial-polkit-agent.service").read_text().splitlines(),
            "incorrect agent executable")
    portal = f"{binary}/denial-portal --dialog {package}/lib/denial-apps/polkit"
    for line, path in (("ExecStart=", units / "denial-portal.service"),
                       ("Exec=", package / "share/dbus-1/services/org.freedesktop.impl.portal.desktop.denial.service")):
        require(line + portal in path.read_text().splitlines(), "unresolved portal activation")
    routing = system / "etc/xdg/xdg-desktop-portal/denial-portals.conf"
    require("denial;gtk" in routing.read_text(), "denial portal preferences unavailable")
    require(not (package / "lib/systemd/system/denial-protect@.service").exists(),
            "unexpected privileged unit")
    require(not (package / "share/polkit-1/rules.d").exists(), "unexpected policy rules")
    wrapper = (binary / "denial-session").read_text()
    require("LIBSEAT_BACKEND" in wrapper and "logind" in wrapper
            and "/run/seatd.sock" not in wrapper, "wrong seat backend")
    for p in (binary / "deniald", binary / "denialctl", binary / "denial-portal",
              binary / "denial-settings", binary / "denial-polkit-agent",
              package / "lib/denial/flutter/lib/libapp.so",
              package / "lib/denial/flutter/lib/libflutter_engine.so"):
        with p.open("rb") as f:
            header = f.read(20)
        require(header[:7] == b"\x7fELF\x02\x01\x01" and header[18:20] == b"\xb7\0",
                "wrong ELF architecture " + p.name)
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(HOME=tmp, XDG_RUNTIME_DIR=tmp, PATH="/nonexistent", LANG="C")
        ctl = subprocess.run([binary / "denialctl", "--version"], check=True, env=env,
                             text=True, capture_output=True, timeout=30).stdout.strip()
        code = runpy.run_path(str(launcher))
        # The vendor launcher only checks whether this is a character device.
        # No compositor is run and this fixture grants no real device access.
        panel = {"card": "/dev/null", "connector": "DSI-1", "touch_registered": False}
        for touch in (False, True):
            report = code["preflight"](code["session_env"](env, panel, touch=touch), panel)
            require(report["launcher_check"] and not report["scanout_verified"]
                    and not report["user_manager_checked"], "bad launcher result")
        require(not (Path(tmp) / ".local").exists(), "preflight created persistent state")
        for mode in ("session", "touch"):
            result = subprocess.run([launcher, mode], env=dict(env, WAYLAND_DISPLAY="already-running"),
                                    text=True, capture_output=True, timeout=15)
            require(result.returncode == 2 and "GDM" in result.stderr,
                    "nested start was not refused cleanly")
    return {"target": "aarch64-linux", "denialctl": ctl, "deniald": report["version"],
            "registered_sessions": ["gnome", "denial", "denial-touch"],
            "registered_user_units": 3, "checked_profiles": ["desktop", "mobile"],
            "launcher_check_with_placeholder_device": True, "seat_backend": "logind",
            "nested_start_refused": True, "portal_dialog_linked": True,
            "tablet_verified": False, "scanout_verified": False, "touch_verified": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("package", "desktops", "system"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    print(json.dumps(check(args.package, args.desktops, args.system), indent=2, sort_keys=True))
