"""Prepare virtual DRM modules from a pinned ARM64 ISO or its Nix store output.

These modules are only for the QEMU test fixture. No real-device inputs.
No extraction of bootloader, firmware, user data or arbitrary target files.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess

SHA = "773b45aabce9f6a5186c688a46f36cce1f402cad057921c179cadcaa8886139a"
ISO_SIZE = 1842038784
SQUASH_OFFSET = 211050496  # '/nix-store.squashfs' at ISO LBA 103052
ROOT = "4xdry34vfdvrsmfwzsbch2xf4jmp4vvx-linux-6.18.68-modules/lib/modules/6.18.68"
GPU = "kernel/drivers/gpu/drm/virtio/virtio-gpu.ko.xz"
INDEX = ("modules.dep", "modules.dep.bin", "modules.builtin", "modules.builtin.bin",
         "modules.builtin.modinfo", "modules.alias.bin", "modules.softdep")
KERNEL = "6.18.68"
MAX_MODULES = 24
# SHA-256 of the canonical file digest map from the signed ARM64 modules output.
SELECTION_SHA = "bb7aec21ee3755016c39c2f8b2c52cac516af21f872a488c72d14592f7b4fe65"


def hash_of(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def dep_path(p):
    path = PurePosixPath(p)
    if not re.fullmatch(r"kernel/[A-Za-z0-9_./+-]+\.ko(?:\.(?:xz|zst|gz))?", p) or \
            path.is_absolute() or ".." in path.parts or "." in path.parts:
        raise ValueError("unsafe official module path in dependency list")
    return str(path)


def selected(data):
    dep = {}
    for l in data.splitlines():
        k, sep, v = l.partition(":")
        if not sep or not k or k in dep:
            raise ValueError("malformed official module index")
        dep[k] = v.split()
    need = {GPU}
    paths = set()
    while need:
        p=dep_path(need.pop())
        if p in paths:
            continue
        if len(paths)>=MAX_MODULES or p not in dep:
            raise ValueError("unsupported virtual GPU closure")
        paths.add(p)
        need.update(dep[p])
    return sorted(paths)


def selection_sha(files):
    data = json.dumps(files, sort_keys=True, separators=(",", ":")).encode("ascii")
    return hashlib.sha256(data).hexdigest()


def run(a):
    if a.out.is_symlink() or a.out.exists():
        raise ValueError("module output already exists")
    if a.iso:
        if not a.unsquashfs:
            raise ValueError("the ISO source needs --unsquashfs")
        iso = a.iso.resolve(strict=True)
        if not iso.is_file() or iso.stat().st_size!=ISO_SIZE or hash_of(iso)!=SHA:
            raise ValueError("ISO is not the fixed official 6.18.68 source")
    else:
        store = a.store.resolve(strict=True)
        base = (store / ROOT).resolve(strict=True)
        if not base.is_relative_to(store):
            raise ValueError("module path leaves the supplied store")
    def cat(path, max_bytes):
        if not a.iso:
            file = base / path
            if (file.is_symlink() or not file.resolve(strict=True).is_relative_to(base)
                    or not file.is_file() or not 0 < file.stat().st_size <= max_bytes):
                raise ValueError("unexpected file in virtual module output")
            return file.read_bytes()
        p=subprocess.run([str(a.unsquashfs),"-no-progress","-processors","2","-offset",str(SQUASH_OFFSET),
                          "-cat",str(iso),ROOT+"/"+path],
                         check=True,capture_output=True,timeout=45)
        if not (0<len(p.stdout)<=max_bytes):
            raise ValueError("unexpected size at official module path")
        return p.stdout
    index = cat("modules.dep", 2**21)
    chosen = selected(index.decode("ascii"))
    contents = {k:index if k == "modules.dep" else cat(k, 8*2**20) for k in [*INDEX,*chosen]}
    hashes = {k:hashlib.sha256(b).hexdigest() for k,b in contents.items()}
    if selection_sha(hashes) != SELECTION_SHA:
        raise ValueError("unexpected digest for the pinned virtual GPU files")
    dest = a.out.resolve()
    dest.mkdir(exist_ok=False, parents=False)
    target=dest/"lib"/"modules"/KERNEL
    target.mkdir(parents=True)
    for item,b in contents.items():
        p=target/item
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(b)
        p.chmod(0o444)
    manifest={"kernel":KERNEL,
              "generic_virtual_device_only":True,"files":hashes,"requested_module":"virtio_gpu"}
    if a.iso:
        manifest["official_iso_sha256"] = SHA
    else:
        manifest["nix_module_output"] = ROOT.split("/")[0]
    (dest/"manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
    print("Verified", "official ISO" if a.iso else "pinned Nix output", "with", len(chosen), "virtual GPU modules.")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--iso",type=Path)
    source.add_argument("--store",type=Path,help="Nix store directory containing the pinned modules path")
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--unsquashfs",type=Path)
    run(p.parse_args())


if __name__=="__main__":
    main()
