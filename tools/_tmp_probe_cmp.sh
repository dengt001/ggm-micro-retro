#!/bin/sh
for d in default plughw:0,0 hw:0,0; do
  echo "=== DEV=$d ==="
  /tmp/sndprobe_dyn "$d" 0x90000 48000 0 0 2>&1 | grep -E 'open|params|c=0 |c=100 |DONE'
done
