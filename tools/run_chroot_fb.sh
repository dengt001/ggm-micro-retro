#!/bin/sh
# Run the app inside chroot of the real rootfs with a valid assets.bin,
# then dump the framebuffer twice.
echo 3 > /proc/cpu/alignment 2>/dev/null

if [ ! -d /tmp/r/etc ]; then
  mkdir -p /tmp/r
  mount -t squashfs -o ro /dev/nandd /tmp/r || echo "ROOTFS MOUNT FAIL"
fi
if [ ! -f /tmp/assets.bin ]; then
  mkdir -p /tmp/h
  mount -t ext4 -o ro /dev/nandh /tmp/h 2>/dev/null
  mkdir -p /tmp/d
  mount -t ext4 -o ro /dev/nande /tmp/d 2>/dev/null
  cat /tmp/d/data/DATE01 /tmp/h/IMG05 /tmp/d/data/DATE02 /tmp/d/data/DATE03 \
      /tmp/d/data/DATE04 /tmp/h/ROM05 > /tmp/assets.bin
fi
ln -sf /tmp/assets.bin /tmp/g/assets.bin
ls -l /tmp/g /tmp/assets.bin

if [ ! -d /tmp/r/var/tmp/g ]; then
  mount -t tmpfs tmpfs /tmp/r/var 2>/dev/null
  mkdir -p /tmp/r/var/tmp/g /tmp/r/var/volatile/log /tmp/r/var/run /tmp/r/var/lib
  mount -o bind /dev /tmp/r/dev 2>/dev/null
  mount -o bind /sys /tmp/r/sys 2>/dev/null
  mount -o bind /proc /tmp/r/proc 2>/dev/null
fi
mount -o bind /tmp/g /tmp/r/var/tmp/g 2>/dev/null

killall -9 app 2>/dev/null
sleep 1
/bin/busybox chroot /tmp/r /bin/sh -c 'cd /var/tmp/g && ./app' > /tmp/g/log 2>&1 &
sleep 7
echo "pid=[$(pidof app)]"
echo "--- log"
cat /tmp/g/log
echo "--- fb"
cat /sys/class/graphics/fb0/virtual_size
dd if=/dev/fb0 of=/tmp/fb.raw bs=4096 count=60 2>&1 | tail -1
sleep 3
dd if=/dev/fb0 of=/tmp/fb2.raw bs=4096 count=60 2>&1 | tail -1
md5sum /tmp/fb.raw /tmp/fb2.raw
echo done