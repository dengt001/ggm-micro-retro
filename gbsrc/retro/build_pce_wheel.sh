#!/bin/sh
# Build the PCE / Beetle PCE Fast host with the shared retroapp frontend
# (STOCK_ALIGN + STOCK_NOMIX, software volume, shared retro.cfg, SELECT/state
# chords and serialize support), matching the GB/FC/NGP wheels.
#
# Core: libretro/beetle-pce-fast pinned at PCOMMIT. HuCard only in scope, but
# the upstream CD/CHD/tremor objects are kept because the core links the CD
# interface unconditionally; trimming is a later size optimization. The core
# ships a trimmed zlib (inflate only); those objects are excluded and the full
# build/libz.a is linked because the host gz loader uses gz* APIs.
#
# Output: out/pceapp_wheel_arm (static ARMv5TE musl binary).
set -e
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
cd "$ROOT"

CC="$ROOT/arm-linux-musleabi-cross/bin/arm-linux-musleabi-gcc"
ZL=$ROOT/build/zlibinc
ZLIB=$ROOT/build/libz.a
ALSA=$ROOT/build/libasound.a
COMMON="-Os -march=armv5te -mtune=arm926ej-s -marm -mno-unaligned-access -w"
LINK="-static -no-pie -s -Wl,--gc-sections"

RD=cores/beetle-pce-fast
PCOMMIT=2e08e70fdb558ad865b738d48ffab5b03c4716e7
PATCH="$ROOT/gbsrc/retro/patches/pce-plain-info-data.patch"
SRCMK="$ROOT/gbsrc/retro/pce_sources.mk"
AOBJ=out/arm-pce

if [ ! -d "$RD" ]; then
  echo "== fetch beetle-pce-fast $PCOMMIT"
  mkdir -p cores
  export GIT_TERMINAL_PROMPT=0
  git clone https://github.com/libretro/beetle-pce-fast-libretro.git "$RD"
  git -C "$RD" checkout "$PCOMMIT"
fi

# Idempotent plain info->data fallback for frontends without GAME_INFO_EXT.
if [ -f "$PATCH" ]; then
  if git -C "$RD" apply --check "$PATCH" 2>/dev/null; then
    echo "== apply pce data fallback patch"
    git -C "$RD" apply "$PATCH"
  elif git -C "$RD" apply -R --check "$PATCH" 2>/dev/null; then
    echo "== pce patch already applied"
  else
    echo "ERROR: pce patch does not apply cleanly" >&2
    exit 1
  fi
fi

# Idempotent cap on core-driven frameskip: upstream allows 30 consecutive
# skipped renders (one drawn frame per 31), which looks like a slideshow when
# the audio low-water flag is asserted for a long stretch. 1 = alternate
# render/skip at worst (~30 fps), keeping 60 Hz game logic and input.
FPATCH="$ROOT/gbsrc/retro/patches/pce-frameskip-cap.patch"
if [ -f "$FPATCH" ]; then
  if git -C "$RD" apply --check "$FPATCH" 2>/dev/null; then
    echo "== apply pce frameskip cap patch"
    git -C "$RD" apply "$FPATCH"
  elif git -C "$RD" apply -R --check "$FPATCH" 2>/dev/null; then
    echo "== pce frameskip cap already applied"
  else
    echo "ERROR: pce frameskip cap patch does not apply cleanly" >&2
    exit 1
  fi
fi

mkdir -p "$AOBJ"

# Resolve the authoritative C source list from upstream Makefile.common.
DUMP=$(make -C "$RD" -f "$SRCMK" --no-print-directory ggm-dump-sources)
SRCS=$(printf '%s\n' "$DUMP" | sed -n 's/.*GGMSRCS_START \(.*\) GGMSRCS_END.*/\1/p')
if [ -z "$SRCS" ]; then
  echo "ERROR: failed to resolve PCE source list" >&2
  printf '%s\n' "$DUMP" | tail -20 >&2
  exit 1
fi

PCE_INC="-I$RD -I$RD/mednafen -I$RD/mednafen/include \
-I$RD/mednafen/hw_sound -I$RD/mednafen/hw_cpu -I$RD/mednafen/hw_misc \
-I$RD/libretro-common/include -I$RD/deps/zlib-1.2.11 \
-I$RD/deps/lzma-19.00/include -I$RD/deps/libchdr/include \
-I$RD/deps/zstd/lib"

# Defines taken from the upstream Makefile + Makefile.common logic.
PCE_DEFS="-DFRONTEND_SUPPORTS_RGB565 -DUSE_CHEATS -DNEED_CD -DHAVE_CDROM \
-DHAVE_CHD -D_7ZIP_ST -DZSTD_DISABLE_ASM -DNEED_TREMOR \
-DMEDNAFEN_VERSION_NUMERIC=931 -DWANT_PCE_FAST_EMU -DSTDC_HEADERS \
-D__STDC_LIMIT_MACROS -D__LIBRETRO__ -D_LOW_ACCURACY_ -DINLINE=inline"

compile_one() {
  s="$1"
  o="$AOBJ/$(echo "$s" | tr '/.' '__').o"
  if [ ! -f "$o" ] || [ "$RD/$s" -nt "$o" ]; then
    echo "  CC $s"
    $CC $COMMON -O2 -DNDEBUG $PCE_DEFS $PCE_INC \
      -c "$RD/$s" -o "$o"
  fi
}

echo "== compile PCE core objects (ARM)"
n=0
skipped_zlib=0
for s in $SRCS; do
  case "$s" in
    *deps/zlib-1.2.11/*)
      skipped_zlib=$((skipped_zlib + 1))
      continue
      ;;
  esac
  compile_one "$s"
  n=$((n + 1))
done
echo "core sources compiled: $n (trimmed zlib skipped: $skipped_zlib)"

echo "== compile PCE host (STOCK_ALIGN + STOCK_NOMIX + wheel)"
$CC $COMMON -O2 -DSTOCK_ALIGN -DSTOCK_NOMIX \
  -DCORE_NAME="\"PCE\"" -DCORE_MAX_W=512 -DCORE_MAX_H=243 \
  -I$RD/libretro-common/include -Igbsrc/retro -I$ZL \
  -c gbsrc/retro/retroapp.c -o "$AOBJ/zz_host_pce.o"

OBJS=$(find "$AOBJ" -maxdepth 1 -name '*.o' ! -name 'zz_host_pce.o' | sort)
echo "== link pceapp_wheel_arm ($(echo "$OBJS" | wc -w) objects)"
$CC $LINK "$AOBJ/zz_host_pce.o" $OBJS \
  "$ZLIB" "$ALSA" -lm -lpthread \
  -o out/pceapp_wheel_arm

ls -l out/pceapp_wheel_arm
file out/pceapp_wheel_arm 2>/dev/null || true
sha256sum out/pceapp_wheel_arm
echo "done"
