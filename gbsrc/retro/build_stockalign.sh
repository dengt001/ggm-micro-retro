#!/bin/sh
# Build the STOCK_ALIGN GB对照件: recompile retroapp.c with -DSTOCK_ALIGN,
# reuse the existing Gambatte core objects under out/arm-gb, link a separate
# output. Does NOT touch build_cores.sh or the on-device baseline.
set -e
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
cd "$ROOT"

CC="$ROOT/arm-linux-musleabi-cross/bin/arm-linux-musleabi-gcc"
CXX="$ROOT/arm-linux-musleabi-cross/bin/arm-linux-musleabi-g++"
ZL=$ROOT/build/zlibinc
ZLIB=$ROOT/build/libz.a
COMMON="-Os -march=armv5te -mtune=arm926ej-s -marm -mno-unaligned-access -w"
LINK="-static -no-pie -s -Wl,--gc-sections"
INCDIR="cores/gambatte-libretro/libgambatte/libretro-common/include"

echo "== compile host with STOCK_ALIGN"
$CC $COMMON -DSTOCK_ALIGN -DCORE_NAME="\"Gambatte\"" -DCORE_MAX_W=256 -DCORE_MAX_H=224 \
	-I$INCDIR -Igbsrc/retro -I$ZL \
	-c gbsrc/retro/retroapp.c -o out/arm-gb/zz_host_stockalign.o

echo "== link stockalign GB app"
# exclude the normal zz_host.o, keep all core objects + the stockalign host object
OBJS=$(ls out/arm-gb/*.o | grep -v "zz_host.o" | grep -v "zz_host_stockalign.o")
$CXX $LINK out/arm-gb/zz_host_stockalign.o $OBJS $ZLIB $ROOT/build/libasound.a -lm -lpthread \
	-o out/gbapp_stockalign_arm
ls -l out/gbapp_stockalign_arm
echo "done"
