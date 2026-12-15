#!/bin/sh
# background probe then poll PCM status counters to see if DMA drains
killall sndprobe_dyn 2>/dev/null
/tmp/sndprobe_dyn default 0x90000 48000 0 0 >/tmp/probe_run.log 2>&1 &
PID=$!
i=0
while [ $i -lt 12 ]; do
  sleep 1
  echo "--- poll $i ---"
  cat /proc/asound/card0/pcmC0D0p/status 2>/dev/null || echo "(status empty)"
  i=$((i+1))
done
kill $PID 2>/dev/null
echo "=== probe tail ==="
tail -8 /tmp/probe_run.log
