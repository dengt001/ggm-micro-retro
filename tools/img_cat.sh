#!/bin/bash
# dump one path from a nande.img to stdout. Args: <label> <img-path>
set -u
LABEL="$1"; P="$2"
SRC=$(ls /mnt/c/Users/dengt/Documents/ChatGPT/*/backups/*"$LABEL"/nande.img 2>/dev/null | head -1)
cp "$SRC" /tmp/cat.img
rm -f /tmp/cat.bin
debugfs -R "dump $P /tmp/cat.bin" /tmp/cat.img 2>/dev/null
if [ -f /tmp/cat.bin ] && [ -s /tmp/cat.bin ]; then
  echo "--- $P ($(stat -c%s /tmp/cat.bin) bytes) ---"
  cat /tmp/cat.bin
else
  echo "NOT FOUND: $P"
fi
