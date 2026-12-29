#!/usr/bin/env python3
"""GDM entry point and non-disruptive preflight for the HONOR YLP-W00."""
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile

BIN = Path(__file__).resolve().parent
LOGINCTL = "@loginctl@"
PANEL = re.compile(r"(card[0-9]+)-(DSI-[0-9]+)")
TOUCH = "Honor YLP-W00 T174 Touchscreen"


class Unavailable(RuntimeError):
    pass


def read(path):
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def hardware(root=Path("/")):
    """Only read kernel metadata. Never open an input device or a DRM node."""
    if "honor,ylp-w00" not in read(root / "sys/firmware/devicetree/base/compatible").split("\0"):
        raise Unavailable("Missing honor,ylp-w00 device tree")
    panels = []
    for node in (root / "sys/class/drm").glob("card*-DSI-*"):
        match = PANEL.fullmatch(node.name)
        if (match and read(node / "status") == "connected"
                and "3200x2136" in read(node / "modes").splitlines()):
            panels.append(match.groups())
    if len(panels) != 1:
        raise Unavailable(f"Expected one connected 3200x2136 DSI panel, found {len(panels)}")
    card, connector = panels[0]
    device = root / "dev/dri" / card
    if not device.is_char_device():
        raise Unavailable(f"Missing DRM device {device}")
    inputs = (root / "sys/class/input").glob("event[0-9]*/device/name")
    # The existing ylp-touch service may still be waiting for the first frame.
    return {"card": str(device), "connector": connector,
            "touch_registered": any(read(p) == TOUCH for p in inputs)}


def initial_outputs(connector):
    return (f"primary={connector}\nmode={connector},3200,2136,120000\n"
            f"scale={connector},1.5\n")


def xdg_home(env, variable, suffix):
    base = Path(env.get(variable) or Path(env["HOME"]) / suffix)
    if not base.is_absolute():
        raise Unavailable(f"{variable} must be absolute")
    return base


def seed_outputs(env, connector):
    """Preserve explicit settings and let Denial persist changes after first login."""
    if env.get("DENIAL_OUTPUT_CONFIG") or env.get("DENIAL_SYSTEM_OUTPUT_CONFIG"):
        return
    user = xdg_home(env, "XDG_CONFIG_HOME", ".config") / "denial/outputs.conf"
    if os.path.lexists(user):
        return
    state = xdg_home(env, "XDG_STATE_HOME", ".local/state") / "denial/outputs.conf"
    state.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not os.path.lexists(state):
        # An interrupted first launch or two simultaneous launches must never
        # leave a truncated settings file or replace someone else's edit.
        with tempfile.NamedTemporaryFile(dir=state.parent, mode="w", encoding="ascii") as tmp:
            tmp.write(initial_outputs(connector))
            tmp.flush()
            try:
                os.link(tmp.name, state)
            except FileExistsError:
                pass
    if not stat.S_ISREG(state.lstat().st_mode) or not os.access(state, os.R_OK | os.W_OK):
        raise Unavailable(f"Unsafe or unwritable Denial state at {state}")
    env["DENIAL_OUTPUT_CONFIG"] = str(state)


def local_login(env):
    # A launcher exiting an existing desktop can stop graphical-session.target.
    # Only GDM's fresh local session is allowed to enter this path.
    if os.getuid() == 0 or any(env.get(k) for k in (
            "SSH_CONNECTION", "SSH_TTY", "DISPLAY", "WAYLAND_DISPLAY", "WAYLAND_SOCKET")):
        raise Unavailable("Select Denial at the local GDM login screen")
    session = env.get("XDG_SESSION_ID") or "self"
    if not re.fullmatch(r"[a-zA-Z0-9_]{1,32}", session):
        raise Unavailable("Invalid logind session")
    result = subprocess.run(
        [LOGINCTL, "show-session", session, "-p", "User", "-p", "Type",
         "-p", "Seat", "-p", "Remote", "-p", "Service"],
        text=True, capture_output=True, check=True, timeout=8)
    details = dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)
    required = {"User": str(os.getuid()), "Seat": "seat0", "Remote": "no", "Type": "wayland"}
    if (any(details.get(k) != v for k, v in required.items())
            or not details.get("Service", "").startswith("gdm-")):
        raise Unavailable("No local GDM Wayland login for this user")


def session_env(env, panel, *, touch=False):
    result = dict(env, LIBSEAT_BACKEND="logind", DENIAL_DRM_DEVICE=panel["card"])
    result.pop("SEATD_SOCK", None)
    # Only the mobile startup profile automatically follows text-input focus.
    result["DENIAL_SHELL_PROFILE"] = "mobile" if touch else "desktop"
    return result


def preflight(env, panel):
    # The vendor --check first synchronizes writable display state. Confine
    # that step to a temporary directory even when invoked inside GNOME.
    with tempfile.TemporaryDirectory(prefix="shio-denial-") as scratch:
        outputs = Path(scratch) / "outputs.conf"
        outputs.write_text(initial_outputs(panel["connector"]), encoding="ascii")
        # A build-only preview has no installed Denial user units yet. Keep
        # systemctl away from GNOME's running bus and avoid machine shell
        # overrides while inspecting this exact package.
        probe = dict(HOME=scratch, XDG_STATE_HOME=scratch, XDG_CONFIG_HOME=scratch,
                     XDG_RUNTIME_DIR=scratch, PATH="/nonexistent", LANG="C",
                     DENIAL_SESSION_CONFIG=str(BIN.parent / "etc/denial/session.conf"),
                     DENIAL_OUTPUT_CONFIG=str(outputs), DENIAL_DRM_DEVICE=panel["card"],
                     LIBSEAT_BACKEND="logind", DENIAL_SHELL_PROFILE=env["DENIAL_SHELL_PROFILE"])
        version = subprocess.run([BIN / "deniald", "--version"], env=probe, check=True,
                                 text=True, stdout=subprocess.PIPE, timeout=10).stdout.strip()
        subprocess.run([BIN / "denial-session", "--check"], env=probe, check=True,
                       stdout=subprocess.DEVNULL, timeout=20)
    return dict(panel, version=version, seat_backend="logind", launcher_check=True,
                user_manager_checked=False, scanout_verified=False, touch_verified=False)


def summarize_status(panel, status):
    """Keep only panel measurements and runtime health. Never copy diagnostics."""
    try:
        matches = [o for o in status["outputs"]["outputs"] if o["name"] == panel["connector"]]
        if len(matches) != 1:
            raise Unavailable("Denial did not report a unique internal panel")
        output = matches[0]
        ui = status["ui"]
        active = all(output[k] is True for k in ("connected", "enabled", "powered"))
        generation = ui["generation"]
        scale = output["scale"]
        if (type(generation) is not int or generation < 0 or type(scale) not in (int, float)
                or not 0 < scale <= 64):
            raise Unavailable("Invalid Denial scale or UI generation")
        result = dict(panel, output_active=active, scale=scale, ui_generation=generation,
                      official_ui_running=(generation > 0 and ui["active_mode"] == "official_optimized"
                                           and ui["error"] == ""),
                      scanout_verified=False, touch_verified=False)
        if active:
            mode = output["current_mode"]
            for key in ("width", "height", "refresh_millihz"):
                if type(mode[key]) is not int or mode[key] <= 0:
                    raise Unavailable("Invalid Denial display mode")
                result[key] = mode[key]
        return result
    except (KeyError, TypeError) as error:
        raise Unavailable("Unrecognized Denial status response") from error


def current_status(panel):
    result = subprocess.run([BIN / "denialctl", "--json", "status"], capture_output=True,
                            text=True, timeout=10)
    if result.returncode:
        raise Unavailable("Denial control socket unavailable in this session")
    return summarize_status(panel, json.loads(result.stdout))


def main(args):
    if args not in (["check"], ["status"], ["session"], ["touch"]):
        print("usage: shio-denial {check|status|session|touch}", file=sys.stderr)
        return 2
    try:
        if args in (["session"], ["touch"]):
            local_login(os.environ)
        panel = hardware()
        if args == ["status"]:
            print(json.dumps(current_status(panel), sort_keys=True))
            return 0
        env = session_env(os.environ, panel, touch=args == ["touch"])
        if args == ["check"]:
            print(json.dumps(preflight(env, panel), sort_keys=True))
            return 0
        seed_outputs(env, panel["connector"])
        os.execve(BIN / "denial-session", ["denial-session"], env)
    except (Unavailable, OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        print(f"shio-denial: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
