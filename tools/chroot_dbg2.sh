#!/bin/sh
# Find out why the app segfaults: check kernel segfault lines.
killall -9 app 2>/dev/null
umount /tmp/r/var/tmp/assets.bin 2>/dev/null
touch /tmp/r/var/tmp/assets.bin 2>/dev/null
mount -o bind /tmp/assets.bin /tmp/r/var/tmp/assets.bin 2>&1
ln -sfn /var/tmp/assets.bin /tmp/g/assets.bin
ls -l /tmp/g/assets.bin
cd /tmp/g
/bin/busybox chroot /tmp/r /bin/sh -c 'cd /var/tmp/g && ls -l assets.bin && cat assets.bin | wc -c && ./app; echo exit=$?'
echo "== dmesg segfault lines"
dmesg | grep -i -e segfault -e "user fault" | tail -5
echo "== end"