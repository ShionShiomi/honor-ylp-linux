"""Validate the offline preview's closed set of inputs and read-only bindings."""
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

SRC = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("quick", SRC / "quick-ylp.py")
quick = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(quick)


class OfflineCheck(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.store = self.base / "store"
        self.manifest = self.base / "runtime-paths"
        self.bwrap = self.base / "bwrap"
        self.bwrap.touch()
        self.names = ["z" * 32 + "-" + name for name in (
            "shio-denial-0.7.6-aarch64-linux", "ddcutil-3.0.2", "seatd-0.9.3",
            "glibc-2.44-57", "python3-3.14.10", "systemd-262.2")]
        for i, name in enumerate(self.names):
            ((self.base / "runtime" if i < 3 else self.store) / name).mkdir(parents=True)
        self.manifest.write_text("\n".join(self.names))

    def test_bundle_uses_only_required_runtime(self):
        mounts, pkg, python, loader = quick.mounts(self.base, self.store)
        self.assertEqual(len(mounts), 3 * len(self.names))
        self.assertEqual(mounts[::3], ["--ro-bind"] * len(self.names))
        self.assertEqual(mounts[1], str(self.base / "runtime" / self.names[0]))
        self.assertEqual(mounts[-2], str(self.store / self.names[-1]))
        self.assertEqual(pkg, Path("/nix/store") / self.names[0])
        self.assertEqual(python.name, "python3")
        self.assertEqual(loader.name, "ld-linux-aarch64.so.1")

    def test_missing_or_redirected_store_input(self):
        path = self.store / self.names[-1]
        path.rmdir()
        with self.assertRaises(ValueError):
            quick.mounts(self.base, self.store)
        path.symlink_to(self.base)
        with self.assertRaises(ValueError):
            quick.mounts(self.base, self.store)

    def test_invalid_or_ambiguous_manifest(self):
        for name in ("../../tmp", "--bind", "x"*32+"-a/b", self.names[0],
                     "b"*32+"-python3-3.14.10"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.manifest.write_text("\n".join(self.names+[name]))
                quick.mounts(self.base, self.store)

    def test_sandbox_has_no_desktop_bus_or_devices(self):
        mappings = quick.mounts(self.base, self.store)
        with mock.patch.object(quick,"mounts",return_value=mappings), \
                mock.patch.object(quick,"BWRAP",self.bwrap):
            for device in (False,True):
                cmd = quick.command(self.base, device=device)
                self.assertIn("--unshare-all",cmd)
                self.assertIn("--clearenv",cmd)
                self.assertNotIn("--dev-bind",cmd)
                self.assertNotIn("--bind",cmd)
                self.assertNotIn("/dev/input",cmd)
                self.assertNotIn("/run/user",cmd)
                self.assertEqual("/dev/dri" in cmd,device)
                self.assertEqual("/sys" in cmd,device)
                self.assertEqual(cmd[-1],"board" if device else "package")

    def test_packaging_rejects_another_closure_without_leaving_files(self):
        target = self.base / "output dir"
        target.mkdir()
        proc = subprocess.run(["sh", SRC / "prepare-check.sh", target, self.store, self.manifest],
                              capture_output=True)
        self.assertNotEqual(proc.returncode, 0)
        self.assertEqual(list(target.iterdir()), [])

    def test_packaging_never_replaces_an_existing_archive(self):
        dest = self.base / "YLP-W00-Denial-0.7.6-Check.tar.gz"
        dest.write_bytes(b"keep")
        for link in (False, True):
            if link:
                dest.unlink()
                dest.symlink_to("absent")
            proc = subprocess.run(["sh", SRC / "prepare-check.sh", self.base],
                                  capture_output=True)
            self.assertEqual(proc.returncode, 2)
            self.assertIn(b"already exists", proc.stderr)
            self.assertEqual(dest.is_symlink(), link)
            if not link:
                self.assertEqual(dest.read_bytes(), b"keep")


if __name__=="__main__":
    unittest.main()
