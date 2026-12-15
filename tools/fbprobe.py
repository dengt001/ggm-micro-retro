"""Run the game app inside the FEL recovery system and dump /dev/fb0.

Steps:
  1. mount nande read-only at /tmp/d
  2. build /tmp/assets.bin from DATE01 + IMGxx + DATE02..04 + ROMxx  (slot configurable)
  3. copy app + save.bin to /tmp/g, run ./app there
  4. read fb sysfs, dd the framebuffer to /tmp/fb.raw, pull it locally
  5. kill app

Usage:
  python tools/fbprobe.py [slot]        slot default 5
"""
import os
import socket
import subprocess
import sys
import time

import paramiko

DEVICE_IP = "169.254.215.100"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "out_fb")
PS = (
    "$a=Get-NetAdapter | Where-Object {$_.InterfaceDescription -like '*RNDIS*' -or "
    "$_.InterfaceAlias -like '*RNDIS*' -or $_.InterfaceDescription -like '*Remote NDIS*'} "
    "| Select-Object -First 1; "
    "if($a){(Get-NetIPAddress -InterfaceIndex $a.ifIndex -AddressFamily IPv4 | "
    "Where-Object IPAddress -like '169.254.*' | Select-Object -First 1 -ExpandProperty IPAddress)}"
)


class Dev:
    def __init__(self):
        local_ip = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", PS], text=True).strip()
        if not local_ip:
            raise SystemExit("no RNDIS address found")
        s = socket.socket()
        s.bind((local_ip, 0))
        s.settimeout(30)
        s.connect((DEVICE_IP, 22))
        self.t = paramiko.Transport(s)
        self.t.start_client(timeout=25)
        self.t.auth_none("root")
        print("[conn] local %s -> %s" % (local_ip, DEVICE_IP), flush=True)

    def run(self, cmd, timeout=300):
        c = self.t.open_session()
        c.settimeout(timeout)
        c.exec_command(cmd)
        out = c.makefile("rb").read()
        err = c.makefile_stderr("rb").read().decode(errors="replace")
        rc = c.recv_exit_status()
        txt = out.decode(errors="replace").strip()
        if err.strip():
            txt += "\n[stderr] " + err.strip()
        return rc, txt

    def sh(self, cmd, timeout=300, quiet=False):
        rc, out = self.run(cmd, timeout)
        if not quiet:
            print("--- %s\n%s" % (cmd, out), flush=True)
        return rc, out

    def pull(self, remote, local):
        sf = self.t.open_sftp_client()
        sf.get(remote, local)
        sf.close()
        return os.path.getsize(local)


def main():
    slot = sys.argv[1] if len(sys.argv) > 1 else "5"
    img = "IMG%02d" % int(slot)
    rom = "ROM%02d" % int(slot)
    os.makedirs(OUT, exist_ok=True)
    d = Dev()

    d.sh("umount /tmp/d 2>/dev/null; umount /tmp/r 2>/dev/null; umount /tmp/h 2>/dev/null; "
         "mkdir -p /tmp/d /tmp/r /tmp/g /tmp/h; "
         "mount -t ext4 -o ro /dev/nande /tmp/d 2>&1; "
         "mount -t squashfs -o ro /dev/nandd /tmp/r 2>&1; "
         "mount -t ext4 -o ro /dev/nandh /tmp/h 2>&1; "
         "ls /tmp/h | head -8")

    d.sh("cat /tmp/d/data/DATE01 /tmp/h/%s /tmp/d/data/DATE02 /tmp/d/data/DATE03 "
         "/tmp/d/data/DATE04 /tmp/h/%s > /tmp/assets.bin; ls -l /tmp/assets.bin"
         % (img, rom))

    d.sh("cp /tmp/d/app /tmp/g/app; cp /tmp/d/save.bin /tmp/g/save.bin; "
         "chmod 755 /tmp/g/app; ls -l /tmp/g; free | head -2")

    d.sh("killall -9 app 2>/dev/null; cd /tmp/g && "
         "LD_LIBRARY_PATH=/tmp/g:/tmp/r/usr/lib:/tmp/r/lib nohup ./app "
         "> /tmp/g/log 2>&1 & sleep 6; ps | grep -c app; "
         "cat /sys/class/graphics/fb0/virtual_size; cat /sys/class/graphics/fb0/stride; "
         "cat /sys/class/graphics/fb0/bits_per_pixel")

    rc, vs = d.run("cat /sys/class/graphics/fb0/virtual_size")
    rc, st = d.run("cat /sys/class/graphics/fb0/stride")
    rc, bpp = d.run("cat /sys/class/graphics/fb0/bits_per_pixel")
    w, h = [int(x) for x in vs.split(",")]
    st = int(st)
    bpp = int(bpp)
    nbytes = st * h
    print("[fb] %dx%d stride=%d bpp=%d bytes=%d" % (w, h, st, bpp, nbytes), flush=True)

    d.sh("dd if=/dev/fb0 of=/tmp/fb.raw bs=4096 count=%d 2>&1 | tail -1"
         % ((nbytes // 4096) + 1))
    local = os.path.join(OUT, "fb_%s.raw" % slot)
    size = d.pull("/tmp/fb.raw", local)
    print("[pull] %s (%d bytes)" % (local, size), flush=True)

    d.sh("sleep 4; dd if=/dev/fb0 of=/tmp/fb2.raw bs=4096 count=%d 2>&1 | tail -1"
         % ((nbytes // 4096) + 1))
    local2 = os.path.join(OUT, "fb_%s_b.raw" % slot)
    size2 = d.pull("/tmp/fb2.raw", local2)
    print("[pull] %s (%d bytes)" % (local2, size2), flush=True)

    d.sh("cat /tmp/g/log | tail -20")
    d.sh("killall -9 app 2>/dev/null; echo killed")
    print("[done]", flush=True)


if __name__ == "__main__":
    main()