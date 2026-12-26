# SPDX-License-Identifier: GPL-2.0-only
"""Run both stages against a private fake panel, ALSA cards and kernel result."""
import errno
import json
import os
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

assert __debug__
root = Path(__file__).resolve().parents[1]/"desktop"
if __name__ == "__main__" and len(sys.argv) == 2:
    root = Path(sys.argv[1])
policy = (root/"sleep.nix").read_text()
for entry in ('idle-delay = lib.gvariant.mkUint32 600;', 'lock-delay = lib.gvariant.mkUint32 0;',
              'sleep-inactive-battery-type = "suspend";', 'sleep-inactive-battery-timeout = lib.gvariant.mkInt32 900;',
              'sleep-inactive-ac-type = "nothing";', 'HandlePowerKey = "ignore";',
              'power-button-action = "nothing";', 'sleep.py} prepare', 'sleep.py} finish',
              'SuspendState = "freeze";', 'SleepOperation = "suspend";'):
    assert entry in policy, entry
assert 'ylp-dark' not in policy and 'ExecStart =' not in policy
ns = runpy.run_path(str(root/"sleep.py"))
assert not {'enter', 'freeze', 'watch'}.intersection(ns)
service = ns["service"]
before = dict(cycle=8, loops=1, resume=0, rc=0)
after = dict(before, cycle=9)


def check_displays():
    dark = ns["dark"]
    with TemporaryDirectory() as tmp:
        base = Path(tmp)

        def connector(name, enabled, dpms):
            output = base/"drm"/name
            output.mkdir(parents=True, exist_ok=True)
            (output/"enabled").write_text(enabled+"\n")
            (output/"dpms").write_text(dpms+"\n")

        panel = base/"backlight/ylp-panel"
        panel.mkdir(parents=True)
        (panel/"bl_power").write_text("4\n")
        (panel/"actual_brightness").write_text("0\n")
        connector("card1-DSI-1", "disabled", "Off")
        assert dark(base)
        connector("card10-DP-1", "enabled", "On")
        assert dark(base)
        connector("card1-DP-1", "enabled", "Off")
        connector("card1-DP-2", "disabled", "On")
        assert dark(base)
        connector("card1-DP-2", "enabled", "On")
        assert not dark(base)
        connector("card1-DP-2", "disabled", "Off")
        assert dark(base)
        connector("card1-DP-1", "enabled", "unknown")
        try:
            dark(base)
        except RuntimeError as exc:
            assert "invalid DP status" in str(exc)
        else:
            raise AssertionError("accepted an invalid DP state")
        connector("card1-DP-1", "disabled", "Off")
        connector("card1-DSI-1", "enabled", "On")
        assert not dark(base)
        connector("card1-DSI-1", "disabled", "Off")
        (panel/"actual_brightness").write_text("1\n")
        assert not dark(base)


def check(expected, *, lock=True, off=0, busy=False, failed=False, error=False,
          unlock=False, receipt=after, seconds=60, rejected=False, handshake=False,
          count=1, held=False, old_module=False, late_busy=False, stale=False,
          missing=False, change=False, active=False, new_fault=False):
    with TemporaryDirectory() as tmp:
        d = Path(tmp).resolve()
        for name, value in dict(state="", armed="1", failed="Y" if failed else "N",
                                wakeup_count="8\n", sleep_held="N", sleep_cycles="9").items():
            (d/name).write_text(value)
        if old_module:
            (d/"sleep_held").unlink()
        playback = d/"card3/pcm0p/sub0/status"
        capture = d/"card0/pcm2c/sub0/status"
        for p in (playback, capture):
            p.parent.mkdir(parents=True)
            p.write_text("closed")
        if not missing:
            (d/"YLPSpk40").symlink_to("card3")
        if active:
            playback.write_text("state: RUNNING")
        if busy:
            capture.write_text("state: RUNNING")
        now = [0]
        calls = []
        checked = []
        def panel():
            if error:
                raise OSError("backlight")
            if late_busy:
                capture.write_text("state: RUNNING")
            return now[0] >= off
        def locked():
            checked.append(1)
            if change and len(checked) == 2:
                return "other"
            return "s" if lock and not (unlock and now[0]) else None
        def write(path, data):
            assert path == d/"wakeup_count" and data == b"8\n"
            calls.append(data)
            if handshake:
                raise OSError(errno.EINVAL, "event arrived")
        def kernel(data):
            (d/"proc").write_text(" ".join(f"{k}={v}" for k, v in data.items()) if data else "")
        kernel(before)
        ns_end = int(seconds * 1e9)
        env = {"INVOCATION_ID": "a"*32, "SERVICE_RESULT": "exit-code" if rejected else "success",
               "EXIT_CODE": "exited", "EXIT_STATUS": "1" if rejected else "0"}
        with patch.dict(service.__globals__, locked=locked, dark=panel, FAULT=d/"fault",
                        POWER=d, PARAMS=d, ASOUND=d, PENDING=d/"pending", RESULT=d/"proc",
                        RECEIPT=d/"log", write_control=write,
                        offset=iter([(0, 1), (ns_end, ns_end+1)]).__next__), \
                patch("time.monotonic", lambda: now[0]), \
                patch("time.sleep", lambda n: now.__setitem__(0, now[0]+n)), patch.dict(os.environ, env):
            try:
                service("prepare")
            except (OSError, RuntimeError):
                assert expected == "precheck-rejected" and not (d/"pending").exists()
                first = (d/"log").read_bytes()
                service("finish")
                assert (d/"log").read_bytes() == first
            else:
                assert (stale or expected != "precheck-rejected") and not (d/"log").exists()
                assert len(calls) == 1
                kernel(receipt)
                (d/"sleep_cycles").write_text(str(9 + count))
                if held:
                    (d/"sleep_held").write_text("Y")
                if new_fault:
                    (d/"failed").write_text("Y")
                if stale:
                    os.environ["INVOCATION_ID"] = "b"*32
                try:
                    service("finish")
                except (OSError, RuntimeError):
                    assert expected not in ("returned", "short-wake")
                else:
                    assert expected in ("returned", "short-wake")
                assert (d/"pending").exists() == stale
                assert len(calls) == 1
            result = json.loads((d/"log").read_text())
            assert result["outcome"] == expected, result
            assert len(calls) == int(handshake or stale or expected != "precheck-rejected")
            assert now[0] <= 4.21 and (d/"armed").read_text() == "1" and not (d/"state").read_text()
            assert (d/"fault").exists() == bool(not stale and receipt and receipt["resume"])
            if (d/"fault").exists():
                assert result["errno"] == -receipt["rc"]
                try:
                    service("prepare")
                except RuntimeError as exc:
                    assert "unresolved" in str(exc)
                else:
                    raise AssertionError("lost resume latch")
                assert len(calls) == 1
            if busy or failed or error or not lock:
                assert not now[0]


check_displays()
check("returned", off=2.5)
check("returned", active=True)
for case in [dict(lock=False), dict(off=9), dict(busy=True), dict(failed=True), dict(error=True),
             dict(unlock=True, off=1), dict(handshake=True), dict(missing=True),
             dict(old_module=True), dict(late_busy=True), dict(change=True)]:
    check("precheck-rejected", **case)
check("short-wake", seconds=1)
check("request-rejected", receipt=before, seconds=0, rejected=True)
check("no-measurable-residency", receipt=dict(after, loops=0), seconds=0)
check("kernel-failed", receipt=dict(after, rc=-16), seconds=0, rejected=True)
check("kernel-failed", rejected=True)
check("resume-failed", receipt=dict(after, rc=-5, resume=-5), rejected=True, held=True)
check("rollback-failed", receipt=dict(after, rc=-16, resume=-5), seconds=0, rejected=True)
check("unknown", receipt=None)
check("unknown", receipt=dict(after, cycle=10))
check("precheck-rejected", stale=True)
for case in (dict(count=0), dict(count=2), dict(held=True), dict(new_fault=True)):
    check("pcm-failed", **case)
print("PASS GNOME policy, DSI/DP blanking, lock, PCM40 ownership, capture veto, rejection, rollback and resume latch")
