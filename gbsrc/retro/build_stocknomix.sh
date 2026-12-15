#!/bin/sh
# Build the STOCK_NOMIX GB audio probe (v2): STOCK_ALIGN path plus compiled-out
# mixer init. Single variable change vs v1 (gbapp_stockalign_arm): do not open
# any mixer/control element, mirroring the stock app which only does PCM.
# Reuses existing Gambatte core objects under out/arm-gb. Does NOT touch
# build_cores.sh or the on-device baseline.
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

echo "== compile host with STOCK_ALIGN + STOCK_NOMIX"
$CC $COMMON -DSTOCK_ALIGN -DSTOCK_NOMIX \
	-DCORE_NAME="\"Gambatte\"" -DCORE_MAX_W=256 -DCORE_MAX_H=224 \
	-I$INCDIR -Igbsrc/retro -I$ZL \
	-c gbsrc/retro/retroapp.c -o out/arm-gb/zz_host_stocknomix.o

echo "== link stocknomix GB app"
OBJS=$(ls out/arm-gb/*.o | grep -v "zz_host.o" | grep -v "zz_host_stockalign.o" | grep -v "zz_host_stocknomix.o")
$CXX $LINK out/arm-gb/zz_host_stocknomix.o $OBJS $ZLIB $ROOT/build/libasound.a -lm -lpthread \
	-o out/gbapp_stocknomix_arm
ls -l out/gbapp_stocknomix_arm
echo "done"
