#!/bin/sh
# A read-only accessory for networkless QEMU validation. Not an OS image.
set -eu
{ [ "$#" = 3 ] || [ "$#" = 4 ]; } || exit 2
route=${4:-software-default}
case "$route" in software-default|software-offscreen|software-single|software-locked) ;; *) exit 2;; esac
top=$1
kmods=$2
out=$3
printf '%s\n' "$top" | grep -Eq '^/nix/store/[0-9a-z]{32}-nixos-system-ylp-w00-[A-Za-z0-9._+-]+$'
case "$out" in /*) ;; *) exit 2;; esac
if [ -e "$out" ] || [ -L "$out" ]; then echo 'Output already exists' >&2; exit 2; fi
B=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
t=$(mktemp -d)
trap 'rm -r -- "$t"' EXIT
mkdir -m0755 "$t/files" "$t/files/kmods"
install -m0555 "$B/guest-bootstrap.sh" "$B/guest-session.sh" "$t/files/"
install -m0444 "$B/guest-probe.py" "$B/render_stats.py" "$t/files/"
printf '%s\n' "$top" > "$t/files/expected-toplevel"
printf '%s\n' "$route" > "$t/files/render-route"
python3 -IB - "$kmods" "$t/files/kmods" <<'PY'
import hashlib,json,re,shutil,sys
from pathlib import Path,PurePosixPath
source,dest=(Path(v).resolve(strict=True) for v in sys.argv[1:])
manifest=source/"manifest.json"
m=json.loads(manifest.read_text())
assert m["kernel"]=="6.18.68" and m["generic_virtual_device_only"] is True
assert m["official_iso_sha256"]=="773b45aabce9f6a5186c688a46f36cce1f402cad057921c179cadcaa8886139a"
assert m["requested_module"]=="virtio_gpu" and len(m["files"])<32
for name,sha in m["files"].items():
    p=PurePosixPath(name)
    assert not p.is_absolute() and ".." not in p.parts
    assert re.fullmatch(r"(?:kernel/[A-Za-z0-9_./+-]+\.ko\.xz|modules\.[a-z.]+)",name)
    ab=Path("lib/modules/6.18.68")/name
    original=source/ab
    assert original.resolve().is_relative_to(source) and not original.is_symlink()
    assert 0<original.stat().st_size<8*2**20
    assert hashlib.sha256(original.read_bytes()).hexdigest()==sha
    target=dest/ab
    target.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(original,target)
shutil.copyfile(manifest,dest/"manifest.json")
PY
(cd "$t/files" && find . -type f -print0 | sort -z | xargs -0 sha256sum > "$t/SHA256SUMS")
install -m0444 "$t/SHA256SUMS" "$t/files/SHA256SUMS"
truncate -s 24M "$t/sidecar.ext4"
mkfs.ext4 -q -L SHIO-M6-FIXTURE -d "$t/files" "$t/sidecar.ext4"
python3 -IB - "$t/sidecar.ext4" "$out" <<'PY'
import os, shutil, sys
with open(sys.argv[1], 'rb') as src, open(sys.argv[2], 'xb') as dst:
    shutil.copyfileobj(src, dst)
    os.fchmod(dst.fileno(), 0o444)
PY
