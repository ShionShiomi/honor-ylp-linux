#!/usr/bin/env bash
# Run with the prepared Android kit and the patched Droidloom source.
set -euo pipefail
umask 077
ulimit -c 0
here=$(cd "$(dirname "$0")" && pwd)
W=$(realpath "${1:-$here}")
SRC=$(realpath "${2:-$W/src}")
mode=${3:-build}
cd "$W"
CXX=$W/ndk/aosp/prebuilts/clang/host/linux-x86/clang-r584948b
B=$W/ndk/aosp/bionic/libc
A=$W/aosp
D=$SRC/android/media
out=$W/obj
mkdir -p "$out"
(cd vendor && sha256sum --quiet -c inputs.sha256)
flags=(--target=aarch64-linux-android37 -nostdinc++ -nostdlibinc -I"$B" "-ffile-prefix-map=$W=." "-ffile-prefix-map=$SRC=."
    -D__ANDROID_VENDOR__ -D__ANDROID_VNDK__ -DNDEBUG -D_FORTIFY_SOURCE=3
    -mno-outline-atomics -fno-rtti -fstack-protector-strong -mbranch-protection=standard
    -fvisibility-inlines-hidden -fno-exceptions -fPIC -O2 -ffunction-sections -fdata-sections
    -Wall -Wextra -Wno-unused-parameter -Werror -Wno-deprecated-enum-enum-conversion
    -I"$D/droidloom-c2" -I"$D/droidloom-v4l2-c2")
for i in "$CXX"/{android_libc++/platform/aarch64/,}include/c++/v1 \
    "$B"/{include,kernel/uapi/asm-arm64,kernel/android/uapi,kernel/uapi} "$W/gen/include" \
    "$A"/frameworks/av/media/{codec2/{core,vndk,hal/aidl,hal/common},module/foundation}/include \
    "$A"/frameworks/native/libs/{arect,nativebase,nativewindow}/include \
    "$A"/frameworks/native/libs/binder/ndk/include_{cpp,ndk,platform} \
    "$A"/system/core/{libcutils,libsystem,libutils,libutils/binder}/include \
    "$A"/system/{libbase,logging/liblog,media/audio,libhidl/base,libhwbinder}/include \
    "$A"/hardware/libhardware/include_all; do
    test -d "$i" || { echo "Missing $i"; exit 1; }
    flags+=(-isystem "$i")
done
compile(){
    local path=$1 obj=$2
    shift 2
    local key
    key=$(printf '%s\0' "$TARGET_CLANG" "${flags[@]}" "$path" "$@" | sha256sum)
    if [[ -f "$out/$obj.o" && -f "$out/$obj.key" && -f "$out/$obj.d" && $(cat "$out/$obj.key") == "$key" ]] &&
        make -sqf "$out/$obj.d" "$out/$obj.o" --eval="$out/$obj.o: ; @false" 2>/dev/null; then return; fi
    "$TARGET_CLANG" "${flags[@]}" "$@" -MD -MF "$out/$obj.d" -c "$path" -o "$out/$obj.o" \
        >"$out/$obj.log" 2>&1 || { head -12 "$out/$obj.log"; return 1; }
    echo "$key" > "$out/$obj.key"
    echo Built "$obj"
}
compile "$B/arch-common/bionic/crtbegin.c" crt -x c -std=gnu17
compile "$B/arch-common/bionic/crtend.S" end -D__ASSEMBLY__ -x assembler-with-cpp
compile "$B/arch-common/bionic/crtbrand.S" brand -D__ASSEMBLY__ -DPLATFORM_SDK_VERSION=37 -x assembler-with-cpp
pids=()
for f in "$D"/droidloom-{c2,v4l2-c2}/*.cpp; do
    compile "$f" "$(basename "$f" .cpp)" -x c++ -std=c++20 &
    pids+=($!)
done
bad=0
for pid in "${pids[@]}"; do wait "$pid" || bad=1; done
test "$bad" = 0
libs=()
while read -r name; do libs+=("$W/vendor/lib64/$name"); done <"$W/vendor/needed.txt"
link(){
    ld.lld -pie -z now -z relro -z noexecstack -z max-page-size=16384 --build-id=sha1 \
        --gc-sections --pack-dyn-relocs=android+relr --use-android-relr-tags \
        --dynamic-linker /system/bin/linker64 --no-undefined -o "$1" \
        crt.o brand.o "${@:2}" "${libs[@]}" end.o
}
cd "$out"
name=android.hardware.media.c2-service.droidloom
link "$name.full" Component.o DecoderInterface.o Service.o Store.o V4l2{Decoder,Device,Encoder}.o
llvm-strip -s "$name.full" -o "$name"
llvm-readelf -d "$name" | sed -n 's/.*NEEDED.*\[\(.*\)\].*/\1/p' > needed.txt
diff -u "$W/vendor/needed.txt" needed.txt
sha256sum "$name"
if [[ $mode == check || $mode == check-v010 ]]; then
    testflags=()
    testlink=()
    if [[ $mode == check-v010 ]]; then
        testflags+=(-DAUDIT_V010)
        testlink+=(--wrap=ioctl)
    fi
    (cd "$W/vendor" && sha256sum --quiet -c qroot_src/qroot.sha256)
    compile "$here/qcheck.cpp" qcheck -fno-access-control "${testflags[@]}" \
        -isystem "$A/frameworks/av/media/codec2/vndk/internal" -x c++ -std=c++20
    link qcheck "${testlink[@]}" qcheck.o Component.o DecoderInterface.o V4l2{Device,Decoder}.o
    root=$W/vendor/qroot
    timeout 16 qemu-aarch64 -L "$root" -E LD_LIBRARY_PATH="$root/lib64" ./qcheck
fi
