# Build and update the ARM64 kernel on a tablet

[中文](tablet-build.zh-CN.md) · [Build options](build.md) · [Full-system prerequisites](full-build.md)

On an AArch64 tablet already running NixOS, use a regular account with
Bash, Git and Nix including `nix-shell`. The public default profile builds
**Image, the base preview DTB and matching modules**. It omits the integrated
initramfs and recovery volume. It does not install modules, write partitions
or change boot settings. Keep the preview files off the boot path.
The [v0.1.2 daily build](local-build.md) has a separate configuration
and requires local firmware, protected audio inputs and a matching board tree.

## First build

Allow several GiB for Linux sources and objects plus space for the Nix
dependencies and a second source tree during updates. Use an ASCII
workspace path outside Git checkouts without spaces or colons. The first
download needs a network connection. Skip the first clone if you already
have this repository.

```sh
cd "$HOME" &&
  git clone --branch v0.1.2 https://github.com/ydog0654/honor-ylp-linux.git &&
  git clone --depth 1 --branch v7.4 --no-checkout \
    https://github.com/torvalds/linux.git "$HOME/ylp-preview/upstream"
```

You can instead link `upstream` to an existing Linux Git repository with
the [pinned commit](../kernel/upstream). Its checkout is left untouched.

```sh
cd "$HOME/honor-ylp-linux" && tools/preview.sh "$HOME/ylp-preview" full
```

The [launcher](../tools/preview.sh) enters the [pinned Nix shell](../shell.nix).
Look for `Host aarch64` and `Clang aarch64-…` on a tablet. On x86-64 the
same command cross-compiles for ARM64. The launcher delegates patch replay
and digest checks to [prepare.sh](../tools/prepare.sh) and parallel Kbuild
to [build.sh](../tools/build.sh) using `nproc`. For selected objects and
device tree checks only, replace `full` with `check`. A full build includes
these checks.

## Verify the result

Use the directory printed after `PASS full`. See the [output table](build.md#3-link-the-kernel-and-modules)
for Image, the DTB and the relay modules. For each path in `modules.order`,
replace the final `.o` with `.ko` for the corresponding in-tree module.
The launcher also writes `preview.json` with revision and input information
and checks `SHA256SUMS` over that file, the effective configuration, symbol
versions, module order and kernel outputs.

```sh
(cd "$HOME/ylp-preview/obj" && sha256sum --strict -c SHA256SUMS)
```

Archive the list and the files it names with their relative paths before
reusing the workspace if you need a snapshot. The release string alone
cannot identify a matching module set. Neither `PASS check` nor an interrupted
build confirms an existing Image. File verification does not test booting.

## Incremental updates

To reuse cached dependencies and objects without fetching changes, repeat
the same `full` command. Keep `upstream/`, `linux/` and `obj/` in place.
Run one job at a time. Do not clean or reapply patches between builds.
For an existing checkout, fetch tags and use `git switch --detach v0.1.2`
from a clean worktree to reproduce this release. To track
new changes instead, update a clean checkout on main.

```sh
cd "$HOME/honor-ylp-linux" &&
  git switch main &&
  git pull --ff-only origin main &&
  tools/preview.sh "$HOME/ylp-preview" full
```

- Documentation and configuration updates reuse the prepared tree. Kbuild
  resolves the configuration and tracks dependencies. Unchanged configuration
  and external module inputs keep their timestamps.
- On the same Linux base, new patches, board files or preparation logic
  trigger a fresh replay. The launcher checks the old and new manifests,
  preserves timestamps of unchanged patched files, reuses `obj/` and prints
  the previous source location under `previous-…/linux`. Retire that copy
  separately once it is no longer needed.
- A different [upstream commit](../kernel/upstream) requires a fresh workspace
  with that commit. Keep different hosts and [optional profiles](build.md#2-run-the-short-checks)
  in separate output directories.
- For development edit the public patches, `kernel/series` or `board/` and
  maintain `kernel/files.sha256` as described in [Contributing](../CONTRIBUTING.md).
  Edit [preview.config](../kernel/preview.config) for default configuration
  changes. Keep generated `linux/` and `obj/.config` untouched. Investigate
  digest failures before running the build again.
