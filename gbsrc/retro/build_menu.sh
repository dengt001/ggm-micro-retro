#!/bin/sh
# Build the menu launcher (pure C, no libretro core) for the device.
# Output: out/menulauncher_arm (static ARMv5TE musl binary).
set -e
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
cd "$ROOT"

CC="$ROOT/arm-linux-musleabi-cross/bin/arm-linux-musleabi-gcc"
COMMON="-Os -march=armv5te -mtune=arm926ej-s -marm -mno-unaligned-access -w"
LINK="-static -no-pie -s -Wl,--gc-sections"

mkdir -p out
$CC $COMMON gbsrc/retro/menulauncher.c -o out/menulauncher_arm $LINK
ls -l out/menulauncher_arm
file out/menulauncher_arm 2>/dev/null || true
sha256sum out/menulauncher_arm
echo "done"
