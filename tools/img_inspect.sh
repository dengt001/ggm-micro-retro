#!/bin/bash
# Read-only inspector: extract binaries and logs from a nande.img under /tmp.
# Usage: bash img_inspect.sh <label>
set -u
LABEL="$1"
SRC=$(ls /mnt/c/Users/dengt/Documents/ChatGPT/*/backups/*"$LABEL"/nande.img 2>/dev/null | head -1)
if [ -z "${SRC:-}" ]; then echo "IMG NOT FOUND for $LABEL"; exit 1; fi
echo "=== $LABEL ==="
echo "SRC=$SRC"
cp "$SRC" /tmp/inspect.img
echo "--- root listing ---"
debugfs -R "ls /" /tmp/inspect.img 2>&1 | sed 's/debugfs.*//'
echo "--- find retro binaries/logs ---"
debugfs -R "ls /retro" /tmp/inspect.img 2>&1 | sed 's/debugfs.*//'
debugfs -R "ls /retro/log" /tmp/inspect.img 2>&1 | sed 's/debugfs.*//'
for f in gbapp_arm nesapp_arm menulauncher_arm retro.cfg; do
  rm -f /tmp/x.bin
  debugfs -R "dump /retro/$f /tmp/x.bin" /tmp/inspect.img 2>/dev/null
  if [ -f /tmp/x.bin ] && [ -s /tmp/x.bin ]; then
    SZ=$(stat -c%s /tmp/x.bin)
    H=$(sha256sum /tmp/x.bin | cut -c1-32)
    echo "  $f  size=$SZ  sha=$H"
  fi
done
for lg in log/boot.txt log/diag.txt; do
  rm -f /tmp/x.bin
  debugfs -R "dump /retro/$lg /tmp/x.bin" /tmp/inspect.img 2>/dev/null
  if [ -f /tmp/x.bin ] && [ -s /tmp/x.bin ]; then
    echo "--- $lg (tail) ---"
    tail -15 /tmp/x.bin
  fi
done
