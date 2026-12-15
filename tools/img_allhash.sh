#!/bin/bash
# Hash every binary/wrapper inside a nande.img. Args: <label>
set -u
LABEL="$1"
SRC=$(ls /mnt/c/Users/dengt/Documents/ChatGPT/*/backups/*"$LABEL"/nande.img 2>/dev/null | head -1)
cp "$SRC" /tmp/all.img
echo "=== $LABEL ==="
for p in app app.orig app.menu app.wrap-v1 app.wrap-v2-bad app.bak-menu-old \
         retro/gbapp_arm retro/nesapp_arm retro/mdapp_arm retro/menulauncher_arm retro/retro.cfg; do
  rm -f /tmp/h.bin
  debugfs -R "dump /$p /tmp/h.bin" /tmp/all.img 2>/dev/null
  if [ -f /tmp/h.bin ] && [ -s /tmp/h.bin ]; then
    SZ=$(stat -c%s /tmp/h.bin); H=$(sha256sum /tmp/h.bin | cut -c1-16)
    echo "  /$p  size=$SZ  sha=$H"
  fi
done
