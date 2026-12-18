#!/bin/bash
# Host x86_64 headless smoke test for the PCE / Beetle PCE Fast frontend.
#
# The upstream Makefile already builds every core object with the correct
# Mednafen defines/includes. We reuse those *.o (except the trimmed in-tree
# zlib, which lacks the gz* API the host uses) and link them with our own
# retroapp host + an ALSA stub. Then load a gz ROM from a clean directory
# (no gunzipped sibling) to prove the plain info->data fallback works.
#
# Usage: pce_x86_smoke.sh <rom-file> [frames]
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
RD=cores/beetle-pce-fast
NOBJ=out/x86-pce-host
OUT=out/pce_x86
mkdir -p "$NOBJ"

# Full zlib for the host gz decompression path (the core's trimmed zlib only
# has inflate and is excluded from the link to avoid duplicate symbols).
ZLIB_LD="-lz"
if ! printf 'int main(void){return 0;}\n' | $CC -x c - -lz -o /tmp/pce_ztest 2>/dev/null; then
  ZLIB_LD=""
  for z in /lib/x86_64-linux-gnu/libz.so.1 /usr/lib/x86_64-linux-gnu/libz.so.1; do
    [ -f "$z" ] && ZLIB_LD="$z" && break
  done
fi
echo "zlib link: ${ZLIB_LD:-NONE}"

PCE_INC="-I$RD -I$RD/mednafen -I$RD/mednafen/include \
-I$RD/mednafen/hw_sound -I$RD/mednafen/hw_cpu -I$RD/mednafen/hw_misc \
-I$RD/libretro-common/include -I$RD/deps/zlib-1.2.11 \
-I$RD/deps/lzma-19.00/include -I$RD/deps/libchdr/include -I$RD/deps/zstd/lib"

HOST_FLAGS="-O2 -w -DNDEBUG -D__LIBRETRO__ -D_MAX_PATH=2048 \
-DSTOCK_ALIGN -DSTOCK_NOMIX \
-Wno-error=implicit-function-declaration \
-Wno-error=incompatible-pointer-types \
-Wno-error=int-conversion \
-Wno-implicit-function-declaration \
-Wno-incompatible-pointer-types \
-Wno-int-conversion \
-Wno-builtin-declaration-mismatch \
-DCORE_NAME=\"PCE\" -DCORE_MAX_W=512 -DCORE_MAX_H=243 \
-I$RD/libretro-common/include -Igbsrc/retro -I$ROOT/build/zlibinc"

# Make sure the upstream objects (including the plain-data patch) are current.
echo "== build core objects via upstream make (x86)"
make -C "$RD" -j"$(nproc)" >/tmp/pce_make.log 2>&1 || {
  echo "core make failed; tail:"; tail -40 /tmp/pce_make.log; exit 1; }

echo "== compile host + alsa stub"
$CC $HOST_FLAGS -c gbsrc/retro/retroapp.c -o "$NOBJ/zz_host.o"
$CC -O2 -w -c gbsrc/retro/stub_alsa.c -o "$NOBJ/zz_alsa.o"

# All upstream objects except the trimmed zlib (use full system zlib).
mapfile -t CORE_OBJS < <(find "$RD" -name '*.o' \
  ! -path '*/deps/zlib-1.2.11/*' | sort)
echo "== link $OUT with ${#CORE_OBJS[@]} core objects"
$CC -no-pie -O2 "$NOBJ/zz_host.o" "$NOBJ/zz_alsa.o" \
  -Wl,--start-group "${CORE_OBJS[@]}" -Wl,--end-group \
  $ZLIB_LD -lm -lpthread -lrt -ldl -o "$OUT"

SYS="$(mktemp -d /tmp/pcesys.XXXXXX)"
mkdir -p "$SYS/save"
PPM="/tmp/pce_shot.$$.ppm"
LOG="/tmp/pce_run.$$.log"

echo "== run $FRAMES frames: $ROM"
set +e
NOAUDIO=1 "$OUT" "$ROM" --frames "$FRAMES" --fakefb --shot "$PPM" \
  --sysdir "$SYS" >"$LOG" 2>&1
RC=$?
set -e

grep -aE "core=PCE|MDFN|Error|ERROR|FATAL|refused|cannot open|dbg: loop (enter|done)|Segmentation|sig=" \
  "$LOG" | tail -30 || true
echo "exit=$RC"
if [ ! -s "$PPM" ]; then
  echo "NO_SHOT (see $LOG)"
  tail -40 "$LOG"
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
PY

echo "smoke done; sysdir=$SYS log=$LOG ppm=$PPM"
