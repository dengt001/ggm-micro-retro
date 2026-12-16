#!/bin/sh
# Build the FC (QuickNES) host with the same verified audio path as the GB
# wheel build: STOCK_ALIGN + STOCK_NOMIX (never open an ALSA mixer), software
# volume driven by the tp_adc wheel, shared retro.cfg / input / save-state
# frontend. QuickNES core objects are compiled from the pinned source tree in
# cores/libretro_QuickNES_Core (upstream: libretro/QuickNES_Core).
#
# Output: out/nesapp_wheel_arm (static ARMv5TE musl binary). This does not
# touch the GB out/arm-gb objects or gbapp_wheel_arm.
set -e
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
cd "$ROOT"

CC="$ROOT/arm-linux-musleabi-cross/bin/arm-linux-musleabi-gcc"
CXX="$ROOT/arm-linux-musleabi-cross/bin/arm-linux-musleabi-g++"
ZL=$ROOT/build/zlibinc
ZLIB=$ROOT/build/libz.a
COMMON="-Os -march=armv5te -mtune=arm926ej-s -marm -mno-unaligned-access -w"
LINK="-static -no-pie -s -Wl,--gc-sections"

QDIR=cores/libretro_QuickNES_Core
QCOMMIT=26bb785c9deddb66a17717b21bb4e328f03ade32
QINC="-I$QDIR -I$QDIR/nes_emu -I$QDIR/libretro -I$QDIR/libretro/libretro-common/include"
NOBJS=out/arm-nes2

if [ ! -d "$QDIR" ]; then
	echo "== fetch QuickNES $QCOMMIT"
	mkdir -p cores
	git clone https://github.com/libretro/QuickNES_Core.git "$QDIR"
	git -C "$QDIR" checkout "$QCOMMIT"
fi

mkdir -p "$NOBJS"

# Extract SOURCES_CXX from Makefile.common. The list uses $(CORE_DIR) prefixes
# and backslash continuation; resolve both. Only the pinned file list is used
# (nes_emu/tools code generators have their own main() and must not be built).
QSRCS=$(awk -v qdir="$QDIR" '
	BEGIN { inlist=0 }
	/^SOURCES_CXX[[:space:]]*(:=|=)/ { inlist=1 }
	inlist {
		l=$0
		sub(/^SOURCES_CXX[[:space:]]*(:=|=)[[:space:]]*/, "", l)
		gsub(/\\$/, "", l)
		gsub(/\$\(CORE_DIR\)/, qdir, l)
		n=split(l, a, /[[:space:]]+/)
		for (i=1; i<=n; i++) if (a[i] != "") print a[i]
		if ($0 !~ /\\$/) exit
	}
' "$QDIR/Makefile.common")

if [ -z "$QSRCS" ]; then
	echo "ERROR: failed to parse QuickNES SOURCES_CXX from $QDIR/Makefile.common" >&2
	exit 1
fi

echo "== compile QuickNES core objects"
for s in $QSRCS; do
	o="$NOBJS/$(basename "${s%.cpp}").o"
	if [ ! -f "$o" ] || [ "$s" -nt "$o" ]; then
		echo "  CXX $(basename "$s")"
		$CXX $COMMON -O2 -DNDEBUG -D__LIBRETRO__ -DNO_UNALIGNED_ACCESS \
			-DGIT_VERSION='"\"ggm-fc-wheel\""' \
			$QINC -c "$s" -o "$o"
	fi
done

echo "== compile FC host (STOCK_ALIGN + STOCK_NOMIX + wheel)"
$CC $COMMON -DSTOCK_ALIGN -DSTOCK_NOMIX \
	-DCORE_NAME="\"QuickNES\"" -DCORE_MAX_W=256 -DCORE_MAX_H=240 \
	$QINC -Igbsrc/retro -I$ZL \
	-c gbsrc/retro/retroapp.c -o "$NOBJS/zz_host_neswheel.o"

QOBJS=$(find "$NOBJS" -maxdepth 1 -name '*.o' ! -name 'zz_host_neswheel.o' | sort)
echo "== link nesapp_wheel_arm ($(echo "$QOBJS" | wc -w) core objects)"
$CXX $LINK "$NOBJS/zz_host_neswheel.o" $QOBJS \
	$ZLIB "$ROOT/build/libasound.a" -lm -lpthread \
	-o out/nesapp_wheel_arm

ls -l out/nesapp_wheel_arm
file out/nesapp_wheel_arm 2>/dev/null || true
sha256sum out/nesapp_wheel_arm
echo "done"
