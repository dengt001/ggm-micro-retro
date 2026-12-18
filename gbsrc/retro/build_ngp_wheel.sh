#!/bin/sh
# Build the NGP/NGPC (RACE) host with the same verified audio/input/save
# frontend as the GB and FC wheels: STOCK_ALIGN + STOCK_NOMIX (never open an
# ALSA mixer), software volume from the tp_adc wheel, shared retro.cfg,
# SELECT/state chords and serialize support.
#
# Core: libretro/RACE pinned at RCOMMIT. RACE needs no external BIOS: it boots
# through an embedded HLE snapshot (koyote_bin.h) and software BIOS calls.
# The CZ80 sound CPU is used (the DrZ80 ARM assembly path is intentionally
# not built). Output: out/ngpapp_wheel_arm (static ARMv5TE musl binary).
set -e
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
cd "$ROOT"

CC="$ROOT/arm-linux-musleabi-cross/bin/arm-linux-musleabi-gcc"
ZL=$ROOT/build/zlibinc
ZLIB=$ROOT/build/libz.a
COMMON="-Os -march=armv5te -mtune=arm926ej-s -marm -mno-unaligned-access -w"
LINK="-static -no-pie -s -Wl,--gc-sections"

RD=cores/RACE
RCOMMIT=c660d9ab5aafb47aefff90182ca90d319ad9b077
RINC="-I$RD -I$RD/libretro -I$RD/deps/blip -I$RD/libretro-common/include"
NOBJ=out/arm-ngp

if [ ! -d "$RD" ]; then
	echo "== fetch RACE $RCOMMIT"
	mkdir -p cores
	git clone https://github.com/libretro/RACE.git "$RD"
	git -C "$RD" checkout "$RCOMMIT"
fi

mkdir -p "$NOBJ"

# Explicit source list for the pinned RACE revision. The upstream
# Makefile.common has conditionals (DRZ80 vs CZ80, STATIC_LINKING) that a
# naive parser would mix, so the CZ80/libretro-common set is enumerated.
RACE_SRCS="
tlcs900h.c
graphics.c
main.c
flash.c
race-memory.c
ngpBios.c
state.c
sound.c
neopopsound.c
neopop_blip.c
cz80.c
cz80_support.c
libretro/libretro.c
libretro/log.c
deps/blip/Blip_Buffer.c
"

COMMON_SRCS="
compat/compat_posix_string.c
compat/compat_strcasestr.c
compat/compat_strl.c
compat/fopen_utf8.c
encodings/encoding_utf.c
file/file_path.c
file/file_path_io.c
streams/file_stream.c
streams/file_stream_transforms.c
string/stdstring.c
time/rtime.c
vfs/vfs_implementation.c
"

compile_one() {
	s="$1"
	o="$NOBJ/$(echo "$s" | tr '/.' '__').o"
	if [ ! -f "$o" ] || [ "$RD/$s" -nt "$o" ]; then
		echo "  CC $s"
		$CC $COMMON -O2 -DNDEBUG -D__LIBRETRO__ -D_MAX_PATH=2048 -DCZ80 \
			-DGIT_VERSION='"\"ggm-ngp-wheel\""' \
			$RINC -c "$RD/$s" -o "$o"
	fi
}

echo "== compile RACE core objects"
for s in $RACE_SRCS; do
	compile_one "$s"
done

echo "== compile libretro-common support objects"
for s in $COMMON_SRCS; do
	compile_one "libretro-common/$s"
done

echo "== compile NGP host (STOCK_ALIGN + STOCK_NOMIX + wheel)"
$CC $COMMON -DSTOCK_ALIGN -DSTOCK_NOMIX \
	-DCORE_NAME="\"RACE\"" -DCORE_MAX_W=160 -DCORE_MAX_H=152 \
	$RINC -Igbsrc/retro -I$ZL \
	-c gbsrc/retro/retroapp.c -o "$NOBJ/zz_host_ngp.o"

NOBJS=$(find "$NOBJ" -maxdepth 1 -name '*.o' ! -name 'zz_host_ngp.o' | sort)
echo "== link ngpapp_wheel_arm ($(echo "$NOBJS" | wc -w) objects)"
$CC $LINK "$NOBJ/zz_host_ngp.o" $NOBJS \
	$ZLIB "$ROOT/build/libasound.a" -lm -lpthread \
	-o out/ngpapp_wheel_arm

ls -l out/ngpapp_wheel_arm
file out/ngpapp_wheel_arm 2>/dev/null || true
sha256sum out/ngpapp_wheel_arm
echo "done"
