#!/bin/sh
# Debug chroot availability and app start behaviour.
echo "== chroot smoke test"
/bin/busybox chroot /tmp/r /bin/echo hello-inside
echo "rc_echo=$?"
/bin/busybox chroot /tmp/r /bin/sh -c 'ls /; echo pwd=$(pwd); ls /var/tmp/g; ./var/tmp/g/app --help 2>&1 | head -3'
echo "rc_sh=$?"
echo "== app run foreground"
cd /tmp/r/var/tmp/g 2>/dev/null || echo "no game dir"
timeout_out=0
/bin/busybox chroot /tmp/r /bin/sh -c 'cd /var/tmp/g && ./app; echo exit=$?'
echo "rc_outer=$?"