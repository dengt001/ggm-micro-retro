#!/bin/sh
# Correct A/B experiment: run the game app inside chroot of the REAL rootfs.
echo 3 > /proc/cpu/alignment 2>/dev/null

if [ ! -d /tmp/r/etc ]; then
  mkdir -p /tmp/r
  mount -t squashfs -o ro /dev/nandd /tmp/r || echo "ROOTFS MOUNT FAIL"
fi

umount /tmp/r/var/tmp/g 2>/dev/null
umount /tmp/r/var 2>/dev/null
mount -t tmpfs tmpfs /tmp/r/var 2>&1
mkdir -p /tmp/r/var/tmp/g /tmp/r/var/volatile/log /tmp/r/var/run /tmp/r/var/lib
mount -o bind /tmp/g /tmp/r/var/tmp/g 2>&1
mount -o bind /dev /tmp/r/dev 2>&1
mount -o bind /sys /tmp/r/sys 2>&1
mount -o bind /proc /tmp/r/proc 2>&1
echo "--- inside"
ls /tmp/r/var/tmp/g

killall -9 app 2>/dev/null
sleep 1
/bin/busybox chroot /tmp/r /bin/sh -c 'cd /var/tmp/g && ./app' > /tmp/g/log 2>&1 &
sleep 8
P=$(pidof app)
echo "pid=[$P]"
echo "--- log"
cat /tmp/g/log
echo "--- fb size"
cat /sys/class/graphics/fb0/virtual_size
cat /sys/class/graphics/fb0/stride
dd if=/dev/fb0 of=/tmp/fb.raw bs=4096 count=60 2>&1 | tail -1
md5sum /tmp/fb.raw
echo "--- dmesg"
dmesg | tail -4
killall -9 app 2>/dev/null
echo done