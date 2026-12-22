"""Proof/generic-runtime tests; synthetic data never counts as a guest acceptance."""
import copy
import json
import unittest
from pathlib import Path
import subprocess
import sys
import tempfile

from prepare_official_modules import GPU, selected
from verify_guest import StdioMonitor, extract, ppm_metrics
from render_stats import summarize


class RenderAudit(unittest.TestCase):
    def test_no_audit_is_not_zero_submissions(self):
        line='expired completion-tagged output authorization after watchdog timeout completion_id=202\n'
        self.assertEqual(summarize(line*4), {'watchdog_ids':1,'intervals':0})

    def test_intervals(self):
        line='deniald::render_audit source="output_scheduler" ready_published=2 real_submissions=1 presentations=0\n'
        self.assertEqual(summarize(line*2), dict(intervals=2, watchdog_ids=0,
                         ready_published=4,real_submissions=2,presentations=0))

BASE={"stage":"actual-patched-ext4-stage2","pid1":"systemd","uid":15008,
      "extra_seat_group_only":True,"active_seat":True,"same_compositor_peer":True,
      "login_type":"wayland","arch":"aarch64","kernel":"6.18.68",
      "os":{"id":"nixos","version_id":"27.05"},"no_new_privs":True,
      "cap_eff":"0","cap_prm":"0","cap_bnd":"0","mcp_protocol":"2025-11-25",
      "mcp_tool_calls":3,"connected_drm":1,"tablet_verified":False,"denial_active_outputs":1,
      "denial_ui_generation":1,"denial_ui_mode":"official_optimized","mode_width":1280,
      "mode_height":800,"stable_seconds":6.2,
      "wayland_globals":["wl_compositor","wl_output","wl_shm","xdg_wm_base"]}


def protocol(obj=BASE):
    return "\n".join(("SHIO_M6_POLICY_OK=1","SHIO_M6_STAGE=stage2-profile",
                      "SHIO_M6_GRAPHICS=virtio-and-declarative-mesa","SHIO_M6_STAGE=pam-session",
                      "SHIO_M6_EVIDENCE="+json.dumps(obj),"SHIO_M6_CAPTURE=window","SHIO_M6_RETURN=0"))


def ppm(w,h,rgb):
    assert len(rgb)==w*h*3
    return (f"P6\n{w} {h}\n255\n").encode()+rgb


class Proof(unittest.TestCase):
    def test_complete_proof(self):
        self.assertEqual(extract(protocol()),BASE)

    def test_socket_or_exit_alone_never_passes(self):
        for txt in ("SHIO_M6_RETURN=0", "wayland-1 socket exists",
                    protocol().replace("SHIO_M6_CAPTURE=window\n","")):
            with self.assertRaises(ValueError):
                extract(txt)

    def test_capture_requires_real_guest_payload(self):
        before=protocol().split("SHIO_M6_EVIDENCE=",1)[0]
        self.assertIsNone(extract(before,final=False))
        self.assertEqual(extract(protocol().split("\nSHIO_M6_RETURN=",1)[0],final=False),BASE)

    def test_no_privilege_and_same_wl_peer_required(self):
        for k,v in (("cap_eff","1"),("cap_bnd","1"),("uid",0),("no_new_privs",False),
                    ("denial_ui_generation",0),("stable_seconds",.1),("same_compositor_peer",False),
                    ("tablet_verified",True),("denial_active_outputs",0)):
            p=copy.deepcopy(BASE); p[k]=v
            with self.subTest(k=k), self.assertRaises(ValueError):
                extract(protocol(p))

    def test_second_phase_cannot_be_skipped_reordered_or_duplicated(self):
        p=protocol().splitlines()
        for s in ("\n".join(p[1:]),"\n".join(reversed(p)),protocol()+"\nSHIO_M6_RETURN=0"):
            with self.assertRaises(ValueError):
                extract(s)

    def test_unfinished_or_failed_vm(self):
        with self.assertRaises(ValueError):
            extract(protocol().replace("SHIO_M6_RETURN=0","SHIO_M6_RETURN=65"))


class Screen(unittest.TestCase):
    def setUp(self):
        self.w,self.h=128,128
        rgb=b"".join(bytes((32+i%16*13,20+(i//16)%9*22,90)) for i in range(self.w*self.h))
        self.frame=ppm(self.w,self.h,rgb)

    def test_nontrivial_matching_scanout(self):
        m=ppm_metrics(self.frame,(self.w,self.h))
        self.assertGreaterEqual(m["quantized_colors"],5)
        self.assertEqual(m["lit_sample_percent"],100.0)

    def test_black_uniform_or_truncated_are_not_graphics_proof(self):
        for f in (ppm(self.w,self.h,b"\0"*(self.w*self.h*3)),
                  ppm(self.w,self.h,b"\xff"*(self.w*self.h*3)),self.frame[:-5]):
            with self.assertRaises(ValueError):
                ppm_metrics(f,(self.w,self.h))

    def test_display_size_must_match_denial(self):
        with self.assertRaises(ValueError):
            ppm_metrics(self.frame,(self.w*2,self.h))


class Modules(unittest.TestCase):
    def test_only_exact_gpu_dependencies(self):
        dep="kernel/drivers/gpu/drm/drm_shmem_helper.ko.xz"
        self.assertEqual(selected(f"{GPU}: {dep}\n{dep}:\nkernel/other.ko.xz:\n"),sorted([GPU,dep]))

    def test_malformed_unrelated_targets_or_traversal_do_not_copy(self):
        for malformed in (f"{GPU}: /tmp/not-a-module.ko.xz\n",
                          f"{GPU}: kernel/../escape.ko.xz\n",
                          f"{GPU}: kernel/unlisted.ko.xz\n",
                          f"{GPU}:\n{GPU}:\n"):
            with self.assertRaises(ValueError):
                selected(malformed)


class Fixture(unittest.TestCase):
    def test_existing_sidecar_is_never_replaced(self):
        script = Path(__file__).with_name('prepare-guest-fixture.sh')
        top = '/nix/store/' + 'a' * 32 + '-nixos-system-ylp-w00-test'
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'sidecar.ext4'
            out.write_bytes(b'keep')
            link = Path(tmp) / 'dangling'
            link.symlink_to('missing')
            for path in (out, link):
                proc = subprocess.run(['sh', str(script), top, tmp, str(path)], capture_output=True)
                self.assertEqual(proc.returncode, 2)
                self.assertIn(b'Output already exists', proc.stderr)
            self.assertEqual(out.read_bytes(), b'keep')
            self.assertTrue(link.is_symlink())


class Monitor(unittest.TestCase):
    def test_local_monitor_is_limited_to_read_only_fixture_requests(self):
        fake=(
            'import json,sys\n'
            'print(json.dumps({"QMP":{}}),flush=True)\n'
            'for l in sys.stdin:\n'
            '  q=json.loads(l)\n'
            '  assert q["execute"] in {"qmp_capabilities","screendump"}\n'
            '  print(json.dumps({"return":{},"id":q["id"]}),flush=True)\n'
        )
        with subprocess.Popen([sys.executable,"-u","-c",fake],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as p:
            try:
                monitor=StdioMonitor(p)
                monitor.dump(Path("synthetic.ppm"))
                self.assertEqual(monitor.next_id,2)
                with self.assertRaises(ValueError):
                    monitor.request("quit")
                self.assertEqual(monitor.next_id,2)
            finally:
                p.stdin.close()
                self.assertEqual(p.wait(timeout=8),0)


if __name__=="__main__":
    unittest.main()
