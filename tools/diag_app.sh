#!/bin/sh
# Diagnose what the app is doing: process state, mappings, fb content size.
killall -9 app 2>/dev/null
sleep 1
cd /tmp/g || exit 1
LD_LIBRARY_PATH=/tmp/g:/tmp/r/usr/lib:/tmp/r/lib ./app > /tmp/g/log 2>&1 &
sleep 6
P=$(pidof app)
echo "pid=$P"
if [ -z "$P" ]; then
  echo "APP NOT RUNNING"
  cat /tmp/g/log
  exit 0
fi
echo "--- status"
sed -n '1,4p' /proc/$P/status
echo "--- maps (interesting)"
grep -i -e 'fb0' -e 'disp' -e 'assets' -e 'save' -e rw-p /proc/$P/maps | head -20
echo "--- wchan"
cat /proc/$P/wchan
echo
echo "--- log"
cat /tmp/g/log
echo "--- fb sysfs"
for f in virtual_size stride bits_per_pixel state blank pan mode; do
  printf "%s=" "$f"
  cat /sys/class/graphics/fb0/$f 2>/dev/null
done