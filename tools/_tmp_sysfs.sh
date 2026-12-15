#!/bin/sh
for d in 1c23c00.codec 1c22000.daudio sound.2 sound.3 sound.4; do
  echo "=== $d ==="
  find /sys/devices/soc/$d -maxdepth 3 2>/dev/null
  find /sys/devices/$d -maxdepth 3 2>/dev/null
done
echo "=== sound class ==="
ls -l /sys/class/sound/ 2>/dev/null
echo "=== codec regmap ==="
ls /sys/kernel/debug/ 2>/dev/null | head
