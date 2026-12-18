#!/bin/bash
# Host x86_64 headless smoke test for the NGP/RACE frontend.
# Compiles the real RACE core + retroapp with the host gcc (ALSA stubbed),
# loads a ROM, runs N frames under --fakefb, and reports whether the final
# frame has real picture content. Does not touch the device.
#
# Usage: ngp_x86_smoke.sh <rom-file> [frames]
set -e

ROOT="${GGM_ROOT:-/root/ggm}"
cd "$ROOT"

ROM="$1"
FRAMES="${2:-600}"
if [ -z "$ROM" ] || [ ! -f "$ROM" ]; then
  echo "usage: $0 <rom-file> [frames]" >&2
  exit 2
fi

CC=gcc
COMMON="-O2 -w -DNDEBUG -D__LIBRETRO__ -D_MAX_PATH=2048 -DCZ80 \
  -DSTOCK_ALIGN -DSTOCK_NOMIX \
  -Wno-error=implicit-function-declaration \
  -Wno-error=incompatible-pointer-types \
  -Wno-error=int-conversion \
  -Wno-implicit-function-declaration \
  -Wno-incompatible-pointer-types \
  -Wno-int-conversion \
  -Wno-builtin-declaration-mismatch \
  -DCORE_NAME=\"RACE\" -DCORE_MAX_W=160 -DCORE_MAX_H=152"
RD=cores/RACE
RINC="-I$RD -I$RD/libretro -I$RD/deps/blip -I$RD/libretro-common/include -Igbsrc/retro -I$ROOT/build/zlibinc"
NOBJ=out/x86-ngp
OUT=out/ngp_x86
mkdir -p "$NOBJ"

# zlib headers come from the pinned ARM build tree (arch-independent); for the
# x86 link prefer -lz, otherwise link the runtime soname directly.
ZLIB_LD="-lz"
if ! printf 'int main(void){return 0;}\n' | $CC -x c - -lz -o /tmp/ngp_ztest 2>/dev/null; then
  ZLIB_LD=""
  for z in /lib/x86_64-linux-gnu/libz.so.1 /usr/lib/x86_64-linux-gnu/libz.so.1 /lib64/libz.so.1; do
    [ -f "$z" ] && ZLIB_LD="$z" && break
  done
fi
echo "zlib link: ${ZLIB_LD:-NONE}"

RACE_SRCS="tlcs900h.c graphics.c main.c flash.c race-memory.c ngpBios.c
state.c sound.c neopopsound.c neopop_blip.c cz80.c cz80_support.c
libretro/libretro.c libretro/log.c deps/blip/Blip_Buffer.c"

COMMON_SRCS="compat/compat_posix_string.c compat/compat_strcasestr.c
compat/compat_strl.c compat/fopen_utf8.c encodings/encoding_utf.c
file/file_path.c file/file_path_io.c streams/file_stream.c
streams/file_stream_transforms.c string/stdstring.c time/rtime.c
vfs/vfs_implementation.c"

echo "== compile RACE + common (x86)"
for s in $RACE_SRCS; do
  o="$NOBJ/$(echo "$s" | tr '/.' '__').o"
  if [ ! -f "$o" ] || [ "$RD/$s" -nt "$o" ]; then
    $CC $COMMON $RINC -c "$RD/$s" -o "$o"
  fi
done
for s in $COMMON_SRCS; do
  o="$NOBJ/$(echo "$s" | tr '/.' '__').o"
  if [ ! -f "$o" ] || [ "$RD/libretro-common/$s" -nt "$o" ]; then
    $CC $COMMON $RINC -c "$RD/libretro-common/$s" -o "$o"
  fi
done

echo "== compile host + alsa stub"
$CC $COMMON $RINC -c gbsrc/retro/retroapp.c -o "$NOBJ/zz_host.o"
$CC -O2 -w -c gbsrc/retro/stub_alsa.c -o "$NOBJ/zz_alsa.o"

echo "== link $OUT"
$CC "$NOBJ"/*.o $ZLIB_LD -lm -lpthread -o "$OUT"

SYS="$(mktemp -d /tmp/ngpsys.XXXXXX)"
mkdir -p "$SYS/save"
PPM="/tmp/ngp_shot.$$.ppm"
LOG="/tmp/ngp_run.$$.log"

echo "== run $FRAMES frames: $ROM"
set +e
NOAUDIO=1 "$OUT" "$ROM" --frames "$FRAMES" --fakefb --shot "$PPM" \
  --sysdir "$SYS" >"$LOG" 2>&1
RC=$?
set -e

grep -aE "core=RACE|refused|cannot open|dbg: loop (enter|done)|killed|Segmentation" "$LOG" | tail -20 || true
echo "exit=$RC"
if [ ! -s "$PPM" ]; then
  echo "NO_SHOT (see $LOG)"
  tail -30 "$LOG"
  exit 1
fi
ls -l "$PPM"

python3 - "$PPM" <<'PY'
import sys
b = open(sys.argv[1], "rb").read()
assert b[:2] == b"P6", "not P6 ppm"
i = 2
vals = []
while len(vals) < 3:
    while b[i] in b" \t\r\n":
        i += 1
    if b[i] == 35:
        while b[i] != 10:
            i += 1
        continue
    j = i
    while b[i] not in b" \t\r\n":
        i += 1
    vals.append(int(b[j:i]))
w, h, mx = vals
i += 1
px = b[i:i + w * h * 3]
n = w * h
colors = len({px[k:k + 3] for k in range(0, len(px), 3)})
nonblack = sum(1 for k in range(0, len(px), 3) if px[k:k + 3] != b"\0\0\0")
print("ppm %dx%d colors=%d nonblack=%d/%d (%.1f%%)"
      % (w, h, colors, nonblack, n, 100.0 * nonblack / n))
if colors < 8 or nonblack < n * 0.05:
    print("SUSPICIOUS: frame looks blank")
    sys.exit(3)
print("FRAME_OK")
PY

echo "smoke ok; sysdir=$SYS log=$LOG ppm=$PPM"
