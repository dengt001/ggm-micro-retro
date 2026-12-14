#!/bin/sh
# Rebuild the three libretro hosts for the Game Gear Micro (F1C100s, ARMv5TE, soft-float).
# Needs: arm-linux-musleabi-cross toolchain, /tmp/zlib-1.3.1/libz.a, the core object dirs.
set -e
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
cd "$ROOT"

CC="$ROOT/arm-linux-musleabi-cross/bin/arm-linux-musleabi-gcc"
CXX="$ROOT/arm-linux-musleabi-cross/bin/arm-linux-musleabi-g++"
ZL=$ROOT/build/zlibinc
ZLIB=$ROOT/build/libz.a
COMMON="-Os -march=armv5te -mtune=arm926ej-s -marm -mno-unaligned-access -w"
LINK="-static -no-pie -s -Wl,--gc-sections"

build() {
	dir=$1; name=$2; w=$3; h=$4; out=$5; linkcc=$6; incdir=$7; extra=$8
	echo "== $name $w x $h -> $out"
	$CC $COMMON -DCORE_NAME="\"$name\"" -DCORE_MAX_W=$w -DCORE_MAX_H=$h \
		-I$incdir -Igbsrc/retro -I$ZL \
		-c gbsrc/retro/retroapp.c -o out/$dir/zz_host.o
	# exclude the STOCK_ALIGN probe object built by build_stockalign.sh (it
	# defines its own main and would clash with zz_host.o here)
	OBJS=$(ls out/$dir/*.o | grep -v zz_host_stockalign.o)
	$linkcc $LINK $OBJS $ZLIB $ROOT/build/libasound.a -lm -lpthread $extra -o out/$out
	ls -l out/$out
}

build arm-nes2 QuickNES  256 240 nesapp_arm  "$CXX" cores/libretro_QuickNES_Core/libretro/libretro-common/include ""
build arm-gb   Gambatte  256 224 gbapp_arm   "$CXX" cores/gambatte-libretro/libgambatte/libretro-common/include ""

# menu launcher (pure C, no core)
# the menu talks to the framebuffer only, so keep it fully static
$CC $COMMON gbsrc/retro/menulauncher.c -o out/menulauncher_arm -static -no-pie -s -Wl,--gc-sections
ls -l out/menulauncher_arm
echo "done"