"""Boot the declared ARM64 stage-2 filesystem; verify real desktop and MCP proof."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import os
import select
import subprocess
import sys
import tempfile
import time

KERNEL_SHA = "ea1834eb3bba3b249f11e837572885e23ca0e7de331999e985c96fbdac9c9043"
LIMIT = 4 * 1024 * 1024
PHASES = ("POLICY_OK","profile","GRAPHICS","session","EVIDENCE","CAPTURE","RETURN")
GLOBAL_NAMES = ["wl_compositor","wl_output","wl_shm","xdg_wm_base"]


def hash_of(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(2**20),b""):
            h.update(b)
    return h.hexdigest()


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def decode(s):
    obj=json.loads(s)
    expect={
        "stage":"actual-patched-ext4-stage2","pid1":"systemd","uid":15008,
        "cap_eff":"0","cap_prm":"0","cap_bnd":"0","no_new_privs":True,
        "active_seat":True,"same_compositor_peer":True,
        "wayland_globals":GLOBAL_NAMES,"denial_active_outputs":1,
        "denial_ui_mode":"official_optimized","arch":"aarch64","kernel":"6.18.68",
        "mcp_protocol":"2025-11-25","mcp_tool_calls":3,"tablet_verified":False,
    }
    need(isinstance(obj,dict) and all(type(obj.get(k)) is type(v) and obj[k]==v
         for k,v in expect.items()),"unqualified graphics/MCP guest proof")
    backend = obj.get("seat_backend", "seatd")  # M6 fixtures predate the alternative backend.
    need(backend in ("seatd", "logind")
         and obj.get("extra_seat_group_only") is (backend == "seatd")
         and obj.get("no_supplementary_access", False) is (backend == "logind"),
         "unqualified seat access proof")
    need(isinstance(obj.get("os"),dict) and obj["os"].get("id")=="nixos","not the NixOS guest")
    need(obj.get("login_type") in {"tty","wayland"},"not a local PAM session")
    need(type(obj.get("denial_ui_generation")) is int and obj["denial_ui_generation"]>0,
         "Flutter runtime did not stay active")
    need(type(obj.get("connected_drm")) is int and obj["connected_drm"]>=1,"no DRM display observed")
    need(type(obj.get("stable_seconds")) in (int,float) and 6<=obj["stable_seconds"]<=75,
         "observation too short or invalid")
    for field in ("mode_width","mode_height"):
        need(type(obj.get(field)) is int and 128<=obj[field]<=4096,"invalid active display dimensions")
    return obj


def extract(text, final=True):
    order=[]
    result=None
    exact={"POLICY_OK":"1","GRAPHICS":"virtio-and-declarative-mesa","CAPTURE":"window","RETURN":"0"}
    for l in text.splitlines():
        m=re.search(r"(?:^|\s)SHIO_M6_(POLICY_OK|STAGE|GRAPHICS|EVIDENCE|CAPTURE|RETURN|ERROR)=(.*)$",l)
        if not m:
            continue
        name,tail=m.groups()
        if name=="ERROR":
            raise ValueError("guest check failed: "+tail[:160])
        if name=="STAGE":
            need(tail in {"stage2-profile","pam-session"},"unexpected guest stage")
            name={"stage2-profile":"profile","pam-session":"session"}[tail]
        if name in exact:
            need(tail==exact[name],"incorrect "+name)
        need(len(order)<len(PHASES) and PHASES[len(order)]==name,"unexpected guest marker order")
        order.append(name)
        if name=="EVIDENCE":
            result=decode(tail)
    if final:
        need(tuple(order)==PHASES,"guest proof and clean return were not complete")
    elif "CAPTURE" not in order:
        return None
    return result


class BlankScanout(ValueError):
    def __init__(self, details):
        super().__init__("no nontrivial desktop pixels in the active scanout")
        self.details=details


def ppm_metrics(frame, wanted):
    need(len(frame)<=52*1024*1024,"scanout dump exceeds safety bound")
    m=re.match(rb"^P6[ \t\r\n]+([0-9]{1,4})[ \t]+([0-9]{1,4})[ \t\r\n]+255(?:\r\n|\n)",frame)
    need(m,"not a supported QEMU RGB scanout")
    w,h=int(m[1]),int(m[2])
    need((w,h)==wanted,"scanout size does not match the active Denial mode")
    data=memoryview(frame)[m.end():]
    need(len(data)==w*h*3,"truncated scanout")
    palette=set()
    lit=0
    count=0
    for i in range(0,len(data),21):
        r,g,b=data[i:i+3]
        palette.add((r//16,g//16,b//16))
        if max(r,g,b)>=16:
            lit+=1
        count+=1
    fraction=lit/count
    metrics={"width":w,"height":h,"quantized_colors":len(palette),
             "capture_sha256":hashlib.sha256(frame).hexdigest(),
             "all_rgb_bytes_zero":not any(data),
             "lit_sample_percent":round(fraction*100,2)}
    if fraction<.15 or len(palette)<5:
        raise BlankScanout(metrics)
    return metrics


class StdioMonitor:
    """QEMU's standard local QMP pipe. No host listening socket is necessary."""
    def __init__(self,proc):
        self.proc=proc
        self.buffer=b""
        self.next_id=0
        need("QMP" in self.receive(10),"QEMU monitor did not greet")
        self.request("qmp_capabilities")

    def receive(self, seconds):
        until=time.monotonic()+seconds
        fd=self.proc.stdout.fileno()
        while b"\n" not in self.buffer:
            remain=until-time.monotonic()
            need(remain>0 and select.select([fd],[],[],remain)[0],"QEMU monitor did not reply")
            block=os.read(fd,16384)
            need(block,"QEMU monitor disconnected")
            self.buffer+=block
            need(len(self.buffer)<=131072,"unexpectedly large QEMU monitor response")
        line,self.buffer=self.buffer.split(b"\n",1)
        return json.loads(line)

    def request(self,name,args=None):
        need(name in {"qmp_capabilities","screendump"},"not a permitted fixture query")
        self.next_id+=1
        id_=self.next_id
        req={"execute":name,"id":id_}
        if args is not None:
            req["arguments"]=args
        self.proc.stdin.write((json.dumps(req)+"\n").encode("ascii")); self.proc.stdin.flush()
        for _ in range(32):
            response=self.receive(6)
            if response.get("id")==id_:
                need("return" in response,"QEMU refused the read-only scanout")
                return
        raise ValueError("missing QEMU monitor response")

    def dump(self,dest):
        self.request("screendump",{"filename":str(dest)})

def pathval(p):
    p=p.resolve(strict=True)
    need(p.is_file(),"fixture input must be a regular file")
    return str(p).replace(",",",,")


def log_text(path):
    with path.open("rb") as f:
        data=f.read(LIMIT+1)
    need(len(data)<=LIMIT,"guest serial log exceeded safety bound")
    return data.decode("utf8",errors="replace")


def capture_status(path):
    # Incomplete final serial line may appear while QEMU is still writing.
    serial=log_text(path)
    cut=max(serial.rfind("\n"),serial.rfind("\r"))
    return extract(serial[:cut] if cut>=0 else "",final=False)


def capture_frames(proc, monitor, private, mode, *, extended, end, keep=None):
    """Allow slow ARM emulation extra time without changing the graphics test."""
    if keep is not None:
        keep.mkdir(mode=0o700,exist_ok=False)
    frames, observations = [], []
    start = time.monotonic()
    samples, delay = (31, 7) if extended else (8, 4)
    for i in range(1, samples + 1):
        if proc.poll() is not None or time.monotonic() >= end:
            break
        frame = private / f"frame{i}.ppm"
        monitor.dump(frame)
        data = frame.read_bytes()
        if keep is not None:
            shutil.copyfile(frame, keep / frame.name)
        at = round(time.monotonic() - start, 3)
        try:
            metrics = ppm_metrics(data, mode)
        except BlankScanout as blank:
            observations.append(dict(blank.details, sample=i, at=at, nontrivial=False))
        else:
            observations.append(dict(metrics, sample=i, at=at, nontrivial=True))
            frames.append(metrics)
            if len(frames) == 2:
                break
        if i < samples:
            time.sleep(max(0, min(delay, end - time.monotonic())))
    return frames, observations


def run(a):
    limit=960 if a.extended else 420
    need(30<=a.timeout<=limit,f"timeout must be 30–{limit} seconds")
    need(len({p.resolve() for p in (a.kernel,a.rootfs,a.payload,a.serial,a.evidence)})==5,
         "fixture input and output paths overlap")
    for p in (a.kernel,a.rootfs,a.payload):
        pathval(p)
    need(not any(p.exists() or p.is_symlink() for p in (a.serial,a.evidence)),
         "output paths must not exist")
    need(hash_of(a.kernel)==KERNEL_SHA,"unexpected generic ARM64 kernel")
    root_digest=hash_of(a.rootfs)
    now=time.monotonic()
    end=now+a.timeout
    with tempfile.TemporaryDirectory(prefix="shio-m6-") as tmp:
        private=Path(tmp)
        append=" ".join((
          "root=/dev/vda","rootwait","rootfstype=ext4","rw","init=/init","console=ttyAMA0,115200n8",
          "systemd.show_status=1","systemd.unit=kernel-command-line.target",
          "systemd.mask=serial-getty@ttyAMA0.service","systemd.mask=getty@tty1.service",
          "systemd.run_success_action=poweroff","systemd.run_failure_action=poweroff",
          "systemd.journald.forward_to_console=1",
          "systemd.mount-extra=/dev/vdb:/mnt/shio-m6:ext4:ro,nosuid,nodev",
          "systemd.run=/mnt/shio-m6/guest-bootstrap.sh",
        ))
        gpu = 'virtio-gpu-pci'
        if a.seat_backend == "logind":
            append += ' systemd.mask=seatd.service'
        if a.extended:
            append += ' shio_m6.extended=1'
        if a.compact:
            gpu += ',xres=800,yres=600'
            append += ' video=Virtual-1:800x600@60'
        cmd=[str(a.qemu.resolve(strict=True)), "-no-user-config","-nodefaults","-machine","virt","-accel","tcg",
             "-cpu","max","-smp","2","-m",str(a.memory_mib),"-display","none","-monitor","none",
             "-chardev","file,id=serialout,path="+str(a.serial.resolve()).replace(",",",,"),
             "-serial","chardev:serialout","-nic","none","-no-reboot","-qmp","stdio",
             "-kernel",str(a.kernel.resolve()),"-append",append,
             "-drive","if=none,format=raw,snapshot=on,id=root,file="+pathval(a.rootfs),
             "-device","virtio-blk-pci,drive=root",
             "-drive","if=none,format=raw,readonly=on,id=sidecar,file="+pathval(a.payload),
             "-device","virtio-blk-pci,drive=sidecar","-device",gpu,
             "-device","qemu-xhci","-device","usb-tablet"]
        for p in a.qemu_data_dir:
            cmd.extend(("-L",str(p.resolve(strict=True))))
        errfile=a.serial.with_name(a.serial.name+".qemu-stderr.log")
        need(errfile.resolve() not in {p.resolve() for p in (a.rootfs,a.payload,a.kernel,a.serial,a.evidence)},
             "QEMU stderr path overlaps a fixture input or output")
        with a.serial.open("xb"):
            pass
        with errfile.open("xb") as err:
            proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err)
            try:
                monitor=StdioMonitor(proc)
                proof=None
                while time.monotonic()<end:
                    proof=capture_status(a.serial)
                    if proof is not None:
                        break
                    if proc.poll() is not None:
                        raise ValueError("QEMU exited before the scanout invitation")
                    time.sleep(.35)
                need(proof is not None and proc.poll() is None,"guest desktop observation timed out")
                need(proof.get("seat_backend","seatd")==a.seat_backend, "wrong guest seat backend")
                frames,observations=capture_frames(
                    proc,monitor,private,(proof["mode_width"],proof["mode_height"]),
                    extended=a.extended,end=end,keep=a.keep_scanout)
                need(proc.wait(timeout=max(.1,end-time.monotonic()))==0,"QEMU did not power off cleanly")
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait(timeout=10)
                proc.stdin.close()
                proc.stdout.close()
        serial = log_text(a.serial)
        verified=extract(serial,final=True)
        verified['compact_requested']=a.compact
        verified['compact_observed']=(verified['mode_width'],verified['mode_height'])==(800,600)
        # Cumulative snapshots, never sum repeated observations.
        verified['render_snapshots'] = [json.loads(row) for row in
            re.findall(r'M7_STATS=(\{[^\r\n]{1,2048}\})', serial)[:18 if a.extended else 4]]
    need(hash_of(a.rootfs)==root_digest,"the original rootfs changed")
    verified.update({"readonly_scanout_samples":frames,"scanout_observations":observations,
                     "virtual_scanout_verified":len(frames)==2,
                     "rootfs_sha256":root_digest,"rootfs_unchanged":True,
                     "shipped_accounts_locked":True,"isolated_guest":True,
                     "renderer_mode":"Mesa software via generic virtio GPU","guest_memory_mib":a.memory_mib,
                     "extended_capture":a.extended,
                     "hardware_acceleration_verified":False,"elapsed_seconds":round(time.monotonic()-now,2)})
    if len(frames)!=2:
        partial=a.evidence.with_name(a.evidence.name+".partial.json")
        need(partial.resolve() not in {p.resolve() for p in (a.rootfs,a.payload,a.kernel,a.serial,a.evidence)},
             "partial evidence would overlap a fixture input or output")
        with partial.open("x") as f:
            json.dump(verified,f,indent=2,sort_keys=True); f.write("\n")
        raise ValueError("Wayland and MCP verified; did not capture two populated desktop scanouts")
    with a.evidence.open("x") as f:
        json.dump(verified,f,indent=2,sort_keys=True); f.write("\n")
    print(json.dumps(verified,sort_keys=True))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("qemu","kernel","rootfs","payload","serial","evidence"):
        p.add_argument("--"+k,required=True,type=Path)
    p.add_argument("--qemu-data-dir",nargs="*",default=[],type=Path)
    p.add_argument("--keep-scanout",type=Path,help="Optional local synthetic fixture outputs; do not upload.")
    p.add_argument("--timeout",default=255,type=int)
    p.add_argument("--memory-mib",type=int,choices=[1536,2048,3584],default=3584)
    p.add_argument("--seat-backend",choices=["seatd","logind"],default="seatd")
    p.add_argument("--extended",action="store_true",help="Allow a longer first raster on TCG")
    p.add_argument('--compact',action='store_true',help='Request 800x600; actual mode is read back from Denial')
    try:
        run(p.parse_args())
    except (ValueError,OSError,RuntimeError,subprocess.TimeoutExpired) as err:
        print(type(err).__name__+": "+str(err).split("\n",1)[0],file=sys.stderr)
        return 1
    return 0


if __name__=="__main__":
    sys.exit(main())
