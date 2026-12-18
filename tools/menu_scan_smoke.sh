#!/bin/bash
# Host-side (x86 Linux) smoke test for menulauncher ROM scanning.
# Builds the menu natively, points it at a throwaway ROM tree, and prints
# the parsed entry list. No device, framebuffer, or input is touched because
# --list returns before fb/input init.
set -e

SRC="${1:-/root/ggm/gbsrc/retro/menulauncher.c}"
if [ ! -f "$SRC" ]; then
  echo "missing menulauncher.c: $SRC" >&2
  exit 2
fi

CC="${CC:-gcc}"
BIN="$(mktemp /tmp/menu_x86.XXXXXX)"
$CC -O2 -w -o "$BIN" "$SRC"

D="$(mktemp -d /tmp/ngpscan.XXXXXX)"
R="$D/retro"
mkdir -p "$R/roms/fc" "$R/roms/gb" "$R/roms/gbc" "$R/roms/ngp"

# Empty files are enough: scan() only looks at names/extensions.
: > "$R/roms/fc/fc_contra.nes.gz"
: > "$R/roms/gb/gb_tetris.gb.gz"
: > "$R/roms/gbc/gbc_ages.gbc.gz"
: > "$R/roms/ngp/ngp_demo.ngp.gz"
: > "$R/roms/ngp/ngpc_color.ngc"
: > "$R/roms/ngp/ngp_raw.npc"

cat > "$R/names.txt" <<EOF
roms/ngp/ngp_demo.ngp.gz=NGP DEMO NAME
roms/ngp/ngpc_color.ngc=NGPC COLOR NAME
EOF

echo "== fake root: $R"
"$BIN" --root "$R" --list
echo "smoke ok (temp bin: $BIN ; temp dir kept: $D)"
