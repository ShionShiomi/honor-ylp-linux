"""GNOME triggers sleep. Validate the locked seat and record the kernel result."""
from pathlib import Path
import errno
import json
import os
import subprocess
import sys
import time

def prop(kind, name, key):
    return subprocess.check_output(["loginctl", "show-"+kind, name, "-p", key, "--value"],
                                   text=True, timeout=3).strip()

def locked():
    try:
        session = prop("seat", "seat0", "ActiveSession")
        if (session and prop("session", session, "User") == "1000"
                and prop("session", session, "Type") == "wayland"
                and prop("session", session, "LockedHint") == "yes"):
            return session
    except subprocess.SubprocessError:
        pass
    return None


POWER = Path("/sys/power")
PARAMS = Path("/sys/module/ylp_pcm40/parameters")
ASOUND = Path("/proc/asound")
PENDING = Path("/run/ylp-sleep/attempt.json")
RESULT = Path("/proc/ylp_sleep_result")
RECEIPT = Path("/run/ylp-sleep-result.json")
FAULT = Path("/run/ylp-resume-failed")


def dark(root=Path("/sys/class")):
    displays = list(root.glob("drm/card*-DSI-1"))
    panel = root/"backlight/ylp-panel"
    if len(displays) != 1:
        raise RuntimeError("missing or ambiguous panel")
    enabled = (displays[0]/"enabled").read_text().strip()
    dpms = (displays[0]/"dpms").read_text().strip()
    power = int((panel/"bl_power").read_text())
    brightness = int((panel/"actual_brightness").read_text())
    if (enabled not in {"enabled", "disabled"} or dpms not in {"On", "Off"}
            or power not in {0, 4} or brightness < 0):
        raise RuntimeError("invalid display status")
    if (enabled, dpms, power, brightness) != ("disabled", "Off", 4, 0):
        return False

    # A connected dock may stay attached while its DP output is blanked.
    card = displays[0].name.removesuffix("-DSI-1")
    for output in displays[0].parent.glob(f"{card}-DP-*"):
        enabled = (output/"enabled").read_text().strip()
        dpms = (output/"dpms").read_text().strip()
        if enabled not in {"enabled", "disabled"} or dpms not in {"On", "Standby", "Suspend", "Off"}:
            raise RuntimeError("invalid DP status")
        if enabled == "enabled" and dpms == "On":
            return False
    return True


def speaker():
    if (PARAMS/"failed").read_text().strip() != "N":
        raise RuntimeError("speaker fault")
    if (PARAMS/"armed").read_text().strip() != "1":
        raise RuntimeError("speaker not armed")
    if (PARAMS/"sleep_held").read_text().strip() != "N":
        raise RuntimeError("speaker suspend gate still held")
    return int((PARAMS/"sleep_cycles").read_text())


def quiet():
    # Only PCM40 has a checked PREPARE before the ADSP awake bit changes.
    owned = (ASOUND/"YLPSpk40/pcm0p/sub0/status").resolve(strict=True)
    found = False
    for pcm in ASOUND.glob("card*/pcm*/sub*/status"):
        if pcm == owned:
            found = True
        elif pcm.read_text().strip() != "closed":
            raise RuntimeError("PCM busy")
    if not found:
        raise RuntimeError("missing PCM40")
    return speaker()


def cycle():
    try:
        values = dict(item.split("=") for item in RESULT.read_text().split())
        return {k: int(values[k]) for k in ("cycle", "loops", "rc", "resume")}
    except (KeyError, ValueError, OSError):
        return None


def offset():
    lo = time.monotonic_ns()
    boot = time.clock_gettime_ns(time.CLOCK_BOOTTIME)
    return boot - time.monotonic_ns(), boot - lo


def classify(before, after, lower, upper, error):
    if not before or not after or after["cycle"] != before["cycle"] + 1:
        return "request-rejected" if error and upper < 1_000_000 else "unknown"
    if after["resume"]:
        return "resume-failed" if lower > 0 else "rollback-failed"
    if error or after["rc"]:
        return "kernel-failed"
    if not after["loops"] or upper < 1_000_000:
        return "no-measurable-residency"
    if lower <= 0:
        return "unknown"
    return "short-wake" if upper < 30_000_000_000 else "returned"


def write_control(path, data):
    # Buffered close can repeat a failed sysfs action and replace its errno.
    with path.open("wb", buffering=0) as control:
        if control.write(data) != len(data):
            raise OSError(errno.EIO, f"short write to {path.name}")


def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data))
    tmp.replace(path)


def prepare(result):
    if FAULT.exists():
        raise RuntimeError("unresolved resume fault")
    before = cycle()
    if not before or before["resume"]:
        raise RuntimeError("missing or failed kernel result")
    session = locked()
    if not session:
        raise RuntimeError("unconfirmed lock")
    deadline = time.monotonic() + 4
    while True:
        quiet()
        if dark():
            break
        if time.monotonic() >= deadline:
            raise RuntimeError("display still on")
        time.sleep(0.2)
        if locked() != session:
            raise RuntimeError("lock changed")
    count = (POWER/"wakeup_count").read_bytes()
    pcm = quiet()
    if locked() != session or not dark() or cycle() != before:
        raise RuntimeError("sleep cancelled")
    if not count.strip().isdigit():
        raise RuntimeError("invalid wakeup count")
    result.update(before=before, start=offset(), pcm_before=pcm)
    write_control(POWER/"wakeup_count", count)


def finish(result):
    end = offset()
    after = cycle()
    service = os.environ.get("SERVICE_RESULT")
    result.update(service=service, exit_code=os.environ.get("EXIT_CODE"),
                  exit_status=os.environ.get("EXIT_STATUS"), after=after)
    before = result["before"]
    start = result.pop("start")
    low, high = end[0] - start[1], end[1] - start[0]
    matched = after and after["cycle"] == before["cycle"] + 1
    rc = after["rc"] if matched else None
    # SERVICE_RESULT describes the process. Only an attributable kernel
    # cycle supplies a kernel errno, never infer it from the exit status.
    outcome = classify(before, after, low, high, service != "success" or rc)
    result.update(outcome=outcome, errno=-rc if rc and rc < 0 else None,
                  linux_ns=[low, high])
    if after and after["resume"]:
        save(FAULT, result)
    try:
        result["pcm_after"] = speaker()
        if outcome in ("short-wake", "returned") and (
                result["pcm_after"] != (result["pcm_before"] + 1) % (1 << 32)):
            raise RuntimeError("missing or repeated PCM40 suspend")
    except (OSError, ValueError, RuntimeError) as exc:
        result["pcm_failure"] = str(exc)
        if outcome in ("short-wake", "returned"):
            result["outcome"] = "pcm-failed"
            raise
    if outcome not in ("short-wake", "returned"):
        raise RuntimeError(outcome)


def service(action):
    invocation = os.environ["INVOCATION_ID"]
    result = dict(invocation=invocation, outcome="precheck-rejected")
    publish = True
    try:
        if action == "prepare":
            if PENDING.exists():
                raise RuntimeError("duplicate preparation")
            prepare(result)
            result["outcome"] = "prepared"
            save(PENDING, result)
            publish = False
            return
        # ExecStopPost also runs on a failed ExecStartPre. Keep the first
        # rejection and never associate another invocation's state with it.
        if not PENDING.exists():
            if RECEIPT.exists():
                previous = json.loads(RECEIPT.read_text())
                if previous.get("invocation") == invocation:
                    publish = False
                    return
            raise RuntimeError("missing preparation")
        pending = json.loads(PENDING.read_text())
        if pending.get("invocation") != invocation:
            raise RuntimeError("stale preparation")
        PENDING.unlink()
        result = pending
        result["outcome"] = "unknown"
        finish(result)
    except Exception as exc:
        result["failure"] = str(exc)
        raise
    finally:
        if publish:
            save(RECEIPT, result)
            print("YLP sleep", result, flush=True)


if __name__ == "__main__":
    if sys.argv[1:] not in (["prepare"], ["finish"]):
        raise SystemExit("expected prepare or finish")
    service(sys.argv[1])
