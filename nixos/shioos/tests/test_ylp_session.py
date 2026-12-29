"""Offline YLP-W00 panel, GDM handoff and non-destructive preflight tests."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ylp_session as ylp


class Tablet(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = {"HOME": tmp.name}
        self.dt = self.write("sys/firmware/devicetree/base/compatible",
                             "honor,ylp-w00\0qcom,kaanapali\0")
        self.add_output("card0-Unknown-1")
        self.add_output("card3-DP-1")
        self.panel = self.add_output("card1-DSI-1")
        self.card = self.root / "dev/dri/card1"
        self.card.parent.mkdir(parents=True)
        self.card.symlink_to("/dev/null")
        self.state = self.root / ".local/state/denial/outputs.conf"

    def write(self, relative, text):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def add_output(self, name):
        base = "sys/class/drm/" + name
        self.write(base + "/modes", "3200x2136\n3200x2136\n")
        return self.write(base + "/status", "connected\n").parent

    def test_uses_dsi_instead_of_first_gpu(self):
        p = ylp.hardware(self.root)
        self.assertEqual((p["card"], p["connector"]), (str(self.card), "DSI-1"))
        self.assertFalse(p["touch_registered"])

    def test_renumbered_panel_and_input(self):
        self.panel.rename(self.panel.with_name("card12-DSI-3"))
        self.card.rename(self.card.with_name("card12"))
        self.write("sys/class/input/event8/device/name", ylp.TOUCH + "\n")
        p = ylp.hardware(self.root)
        self.assertEqual(p["connector"], "DSI-3")
        self.assertTrue(p["card"].endswith("/card12"))
        self.assertTrue(p["touch_registered"])
        self.assertEqual(ylp.initial_outputs("DSI-3"),
                         "primary=DSI-3\nmode=DSI-3,3200,2136,120000\nscale=DSI-3,1.5\n")

    def test_machine_must_match_a_full_compatible_string(self):
        for bad in ("honor,ylp-w00-other\0", "qcom,kaanapali", ""):
            self.dt.write_text(bad)
            with self.assertRaises(ylp.Unavailable):
                ylp.hardware(self.root)

    def test_missing_device_node(self):
        self.card.unlink()
        self.card.touch()
        with self.assertRaises(ylp.Unavailable):
            ylp.hardware(self.root)

    def test_wrong_resolution_or_disconnected_panel(self):
        (self.panel / "modes").write_text("3200x21360\n")
        with self.assertRaises(ylp.Unavailable):
            ylp.hardware(self.root)
        (self.panel / "modes").write_text("3200x2136\n")
        (self.panel / "status").write_text("disconnected\n")
        with self.assertRaises(ylp.Unavailable):
            ylp.hardware(self.root)

    def test_ambiguous_panel(self):
        self.add_output("card0-DSI-2")
        with self.assertRaises(ylp.Unavailable):
            ylp.hardware(self.root)

    def test_keep_personal_changes_across_logins(self):
        ylp.seed_outputs(self.env, "DSI-1")
        self.assertEqual(self.state.read_text(), ylp.initial_outputs("DSI-1"))
        self.assertEqual(self.state.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.env["DENIAL_OUTPUT_CONFIG"], str(self.state))
        self.state.write_text("scale=DSI-1,2\n")
        ylp.seed_outputs({"HOME": str(self.root)}, "DSI-1")
        self.assertEqual(self.state.read_text(), "scale=DSI-1,2\n")

    def test_existing_configuration_wins(self):
        path = self.write(".config/denial/outputs.conf", "scale=DSI-1,2\n")
        ylp.seed_outputs(self.env, "DSI-1")
        self.assertNotIn("DENIAL_OUTPUT_CONFIG", self.env)
        self.assertFalse(self.state.exists())
        self.assertEqual(path.read_text(), "scale=DSI-1,2\n")

    def test_explicit_overrides_and_xdg(self):
        for name in ("DENIAL_OUTPUT_CONFIG", "DENIAL_SYSTEM_OUTPUT_CONFIG"):
            env = dict(self.env, **{name: "/etc/denial/custom.conf"})
            ylp.seed_outputs(env, "DSI-1")
            self.assertEqual(env[name], "/etc/denial/custom.conf")
            self.assertFalse(self.state.exists())
        env = dict(self.env, XDG_STATE_HOME=str(self.root / "state"))
        ylp.seed_outputs(env, "DSI-2")
        self.assertEqual((self.root / "state/denial/outputs.conf").read_text(),
                         ylp.initial_outputs("DSI-2"))
        self.assertFalse(self.state.exists())

    def test_refuse_relative_xdg(self):
        for name in ("XDG_CONFIG_HOME", "XDG_STATE_HOME"):
            with self.assertRaises(ylp.Unavailable):
                ylp.seed_outputs(dict(self.env, **{name: "relative"}), "DSI-1")

    def test_refuse_state_symlinks(self):
        self.state.parent.mkdir(parents=True)
        victim = self.write("other", "unchanged")
        self.state.symlink_to(victim)
        with self.assertRaises(ylp.Unavailable):
            ylp.seed_outputs(self.env, "DSI-1")
        self.assertEqual(victim.read_text(), "unchanged")

    def test_unmodified_gnome_environment_and_no_guest_seat(self):
        env = dict(self.env, LIBSEAT_BACKEND="seatd", SEATD_SOCK="/run/seatd.sock")
        result = ylp.session_env(env, ylp.hardware(self.root))
        self.assertEqual(result["DENIAL_DRM_DEVICE"], str(self.card))
        self.assertEqual(result["LIBSEAT_BACKEND"], "logind")
        self.assertNotIn("SEATD_SOCK", result)
        self.assertNotIn("LIBGL_ALWAYS_SOFTWARE", result)
        self.assertEqual(env["LIBSEAT_BACKEND"], "seatd")

    def test_touch_profile_is_a_separate_login_choice(self):
        panel = ylp.hardware(self.root)
        env = dict(self.env, DENIAL_SHELL_PROFILE="mobile")
        self.assertEqual(ylp.session_env(env, panel)["DENIAL_SHELL_PROFILE"], "desktop")
        self.assertEqual(ylp.session_env(self.env, panel, touch=True)["DENIAL_SHELL_PROFILE"], "mobile")
        self.assertNotIn("DENIAL_SHELL_PROFILE", self.env)

    @mock.patch.object(ylp.os, "execve")
    @mock.patch.object(ylp, "local_login", side_effect=ylp.Unavailable("not a login"))
    def test_failed_seat_check_leaves_files_and_sessions_untouched(self, login, execute):
        with mock.patch.object(ylp, "seed_outputs") as seed, contextlib.redirect_stderr(io.StringIO()):
            for mode in ("touch", "session"):
                self.assertEqual(ylp.main([mode]), 2)
            seed.assert_not_called()
            execute.assert_not_called()

    @mock.patch.object(ylp.os, "getuid", return_value=1000)
    @mock.patch.object(ylp.subprocess, "run")
    def test_local_logind_login_only(self, run, uid):
        good = "User=1000\nRemote=no\nType=wayland\nSeat=seat0\nService=gdm-password\n"
        run.return_value.stdout = good
        ylp.local_login(dict(self.env, XDG_SESSION_ID="c5"))
        self.assertEqual(run.call_args.args[0][2], "c5")
        for before, after in (("1000", "1001"), ("no", "yes"), ("wayland", "x11"),
                              ("seat0", ""), ("gdm-password", "sshd")):
            run.return_value.stdout = good.replace(before, after)
            with self.assertRaises(ylp.Unavailable):
                ylp.local_login(self.env)

    @mock.patch.object(ylp.os, "getuid", return_value=1000)
    @mock.patch.object(ylp.subprocess, "run")
    def test_reject_nested_remote_and_root_before_logind(self, run, uid):
        for key in ("WAYLAND_DISPLAY", "DISPLAY", "SSH_CONNECTION", "WAYLAND_SOCKET", "SSH_TTY"):
            with self.assertRaises(ylp.Unavailable):
                ylp.local_login(dict(self.env, **{key: "active"}))
        uid.return_value = 0
        with self.assertRaises(ylp.Unavailable):
            ylp.local_login(self.env)
        run.assert_not_called()

    @mock.patch.object(ylp.subprocess, "run")
    def test_check_only_uses_temporary_state(self, run):
        panel = ylp.hardware(self.root)
        def probe(cmd, *, env, **kwargs):
            scratch = Path(env["XDG_STATE_HOME"])
            self.assertEqual(str(scratch), env["XDG_CONFIG_HOME"])
            self.assertEqual(str(scratch), env["HOME"])
            self.assertEqual(str(scratch), env["XDG_RUNTIME_DIR"])
            self.assertNotIn("DBUS_SESSION_BUS_ADDRESS", env)
            self.assertEqual(env["DENIAL_SESSION_CONFIG"], str(ylp.BIN.parent / "etc/denial/session.conf"))
            self.assertEqual((scratch / "outputs.conf").read_text(), ylp.initial_outputs("DSI-1"))
            self.assertNotIn("session", cmd)
            return subprocess.CompletedProcess(cmd, 0, stdout="v0.7.6")
        run.side_effect = probe
        env = dict(self.env, DBUS_SESSION_BUS_ADDRESS="private", DENIAL_SESSION_CONFIG="/do-not-run")
        result = ylp.preflight(ylp.session_env(env, panel), panel)
        self.assertFalse(self.state.exists())
        self.assertFalse(result["user_manager_checked"])
        self.assertFalse(result["touch_verified"] or result["scanout_verified"])
        self.assertFalse(Path(run.call_args.kwargs["env"]["XDG_STATE_HOME"]).exists())
        self.assertEqual(run.call_args.args[0][-1], "--check")

    @mock.patch.object(ylp.subprocess, "run")
    def test_read_only_status_keeps_only_panel_fields(self, run):
        output = dict(name="DSI-1", scale=1.5, enabled=True, powered=True, connected=True,
                      description="private monitor serial",
                      current_mode=dict(width=3200, height=2136, refresh_millihz=120000))
        private = dict(outputs=dict(outputs=[{"name": "DP-1"}, output]),
                       ui=dict(active_mode="official_optimized", generation=2, error="",
                               diagnostics=["private diagnostic"]))
        run.return_value = subprocess.CompletedProcess([], 0, stdout=json.dumps(private))
        status = ylp.current_status(ylp.hardware(self.root))
        self.assertEqual(run.call_args.args[0], [ylp.BIN / "denialctl", "--json", "status"])
        self.assertTrue(status["official_ui_running"] and status["output_active"])
        self.assertEqual(status["refresh_millihz"], 120000)
        self.assertEqual(status["scale"], 1.5)
        self.assertFalse(status["scanout_verified"] or status["touch_verified"])
        self.assertNotIn("private", str(status))
        self.assertFalse(self.state.exists())
        output["powered"] = False
        output["current_mode"] = None
        status = ylp.summarize_status(ylp.hardware(self.root), private)
        self.assertFalse(status["output_active"])
        self.assertNotIn("refresh_millihz", status)

    def test_reject_bad_or_missing_panel_status(self):
        panel = ylp.hardware(self.root)
        output = dict(name="DSI-1", scale=1.5, connected=True, enabled=True, powered=True)
        ui = dict(generation=1, active_mode="official_optimized", error="")
        for rows in ([], [output, output], [dict(output, scale=float("nan"))],
                     [dict(output, current_mode={"width": "private"})], [output]):
            with self.subTest(rows=rows), self.assertRaises(ylp.Unavailable):
                ylp.summarize_status(panel, dict(outputs=dict(outputs=rows), ui=ui))

    @mock.patch.object(ylp.os, "execve")
    @mock.patch.object(ylp, "local_login")
    def test_mobile_login_runs_the_pinned_launcher(self, login, execute):
        with mock.patch.dict(os.environ, self.env, clear=True), \
                mock.patch.object(ylp, "hardware", return_value=ylp.hardware(self.root)):
            ylp.main(["touch"])
        login.assert_called_once()
        execute.assert_called_once()
        path, argv, env = execute.call_args.args
        self.assertEqual(path, ylp.BIN / "denial-session")
        self.assertEqual(argv, ["denial-session"])
        self.assertEqual(env["DENIAL_SHELL_PROFILE"], "mobile")
        self.assertEqual(env["DENIAL_DRM_DEVICE"], str(self.card))
        self.assertEqual(env["DENIAL_OUTPUT_CONFIG"], str(self.state))

    @mock.patch.object(ylp.os, "execve")
    def test_no_arguments_never_start_session(self, execute):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(ylp.main([]), 2)
            self.assertEqual(ylp.main(["session", "--force"]), 2)
        execute.assert_not_called()


if __name__ == "__main__":
    unittest.main()
