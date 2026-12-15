#!/bin/sh
# Run app in foreground now, report exit status and kernel messages.
killall -9 app 2>/dev/null
sleep 1
ls -l /dev/snd 2>&1 | head -5
ls -l /dev/fb0 /dev/disp /dev/input 2>&1 | head -6
cd /tmp/g || exit 1
LD_LIBRARY_PATH=/tmp/g:/tmp/r/usr/lib:/tmp/r/lib ./app
echo "exit=$?"
echo "--- dmesg tail"
dmesg | tail -6