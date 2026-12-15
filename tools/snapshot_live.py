"""Live read-only snapshot taken while the stock app is running and making
sound on a NORMAL boot (not FEL recovery).

Normal boot: dropbear runs with `-B` (empty password allowed), root shadow is
empty. This module logs in with password auth instead of auth_none.

Usage:
  python tools/snapshot_live.py            # snapshot, save to backups/live-<ts>/
  python tools/snapshot_live.py --push     # also (re)upload mixprobe_dyn first

Read-only on the device: only cat/ls/ps/ifconfig; mixprobe is a passive mixer
reader. Nothing in nande/nandd is written.
"""
import datetime
import os
import socket
import sys
import subprocess

import paramiko

DEVICE_IP = "169.254.215.100"

PS = (
    "$a=Get-NetAdapter | Where-Object {$_.InterfaceDescription -like '*RNDIS*' -or "
    "$_.InterfaceAlias -like '*RNDIS*' -or "
    "$_.InterfaceDescription -like '*Remote NDIS*'} "
    "| Select-Object -First 1; "
    "if($a){(Get-NetIPAddress -InterfaceIndex $a.ifIndex -AddressFamily IPv4 | "
    "Where-Object IPAddress -like '169.254.*' | Select-Object -First 1 "
    "-ExpandProperty IPAddress)}"
)

SNAPSHOT_SH = r"""#!/bin/sh
echo "===== WHOAMI / UPTIME ====="
id; uptime 2>/dev/null; date 2>/dev/null

echo "===== RUNNING PROCS ====="
ps 2>/dev/null | head -40

echo "===== GPIO SYSFS ====="
ls -la /sys/class/gpio/ 2>&1
for g in /sys/class/gpio/gpio[0-9]*; do
  [ -d "$g" ] || continue
  echo "--- $g"
  echo -n "direction="; cat "$g/direction" 2>&1
  echo -n "value=";     cat "$g/value" 2>&1
  echo -n "edge=";      cat "$g/edge" 2>&1
done

echo "===== PWM SYSFS ====="
ls -la /sys/class/pwm/ 2>&1
for p in /sys/class/pwm/pwmchip0/pwm*; do
  [ -d "$p" ] || continue
  echo "--- $p"
  echo -n "period=";      cat "$p/period" 2>&1
  echo -n "duty_cycle=";  cat "$p/duty_cycle" 2>&1
  echo -n "enable=";      cat "$p/enable" 2>&1
  echo -n "polarity=";    cat "$p/polarity" 2>&1
done

echo "===== CODEC REGS ====="
cat /sys/devices/soc/1c23c00.codec/audio_reg_debug/audio_reg 2>&1

echo "===== DAPM BIAS ====="
cat /sys/kernel/debug/asoc/audiocodec/dapm/bias_level 2>&1

echo "===== MIXER CONTROLS ====="
[ -x /tmp/mixprobe_dyn ] && /tmp/mixprobe_dyn hw:0 2>&1
echo "--- pcm status ---"
cat /proc/asound/card0/pcmC0D0p/status 2>&1
ls /proc/asound/card0/ 2>&1

echo "===== /proc/asound ====="
cat /proc/asound/version 2>&1
cat /proc/asound/cards 2>&1
cat /proc/asound/card0/pcmC0D0p/* 2>&1 | head -40

echo "===== USB / NET ====="
ifconfig 2>&1 | head -30

echo "===== SNAPSHOT DONE ====="
"""


def local_rndis():
    out = subprocess.check_output(
        ["powershell", "-NoProfile", "-Command", PS], text=True).strip()
    if not out:
        raise SystemExit("no RNDIS address found (device connected?)")
    return out


def connect():
    local_ip = local_rndis()
    s = socket.socket()
    s.bind((local_ip, 0))
    s.settimeout(30)
    s.connect((DEVICE_IP, 22))
    t = paramiko.Transport(s)
    t.start_client(timeout=25)
    # normal-boot dropbear: empty password over password auth
    try:
        t.auth_password("root", "")
    except paramiko.SSHException:
        # fallback: some builds still expose auth_none
        t.auth_none("root")
    print("[conn] local %s -> %s" % (local_ip, DEVICE_IP), flush=True)
    return t


def run(t, cmd, timeout=60):
    c = t.open_session()
    c.settimeout(timeout)
    c.exec_command(cmd)
    out = c.makefile("rb").read()
    c.makefile_stderr("rb").read()
    return c.recv_exit_status(), out.decode(errors="replace").strip()


def main():
    push = "--push" in sys.argv
    t = connect()

    if push:
        local = os.path.join("prepared", "mixprobe_dyn")
        if os.path.exists(local):
            data = open(local, "rb").read()
            sf = t.open_sftp_client()
            with sf.open("/tmp/mixprobe_dyn", "wb") as f:
                off = 0
                while off < len(data):
                    f.write(data[off:off + 8192])
                    off += 8192
            sf.close()
            run(t, "chmod +x /tmp/mixprobe_dyn")
            print("[push] mixprobe_dyn -> /tmp", flush=True)

    rc, out = run(t, "sh -c " + _shquote(SNAPSHOT_SH))
    t.close()

    ts = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    dest = os.path.join("backups", "live-" + ts)
    os.makedirs(dest, exist_ok=True)
    out_path = os.path.join(dest, "snapshot.txt")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(out)
    print("[saved] %s" % out_path, flush=True)
    print("=" * 60)
    print(out)


def _shquote(s):
    return "'" + s.replace("'", "'\"'\"'") + "'"


if __name__ == "__main__":
    main()
