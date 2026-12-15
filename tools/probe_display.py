# -*- coding: utf-8 -*-
"""Read-only probe: framebuffer geometry, kernel cmdline, display related files.

Usage: python tools/probe_display.py
"""
import socket, subprocess
import paramiko

DEVICE_IP = '169.254.215.100'
PS = ("$a=Get-NetAdapter | Where-Object {$_.InterfaceDescription -match "
      "'Remote NDIS based Internet Sharing Device' -and $_.Status -eq 'Up'}; "
      "if (@($a).Count -ne 1) { exit 1 }; "
      "(Get-NetIPAddress -InterfaceIndex $a.ifIndex -AddressFamily IPv4 | "
      "Where-Object IPAddress -like '169.254.*' | Select-Object -First 1 -ExpandProperty IPAddress)")

CMDS = [
    ('fb virtual_size', 'cat /sys/class/graphics/fb0/virtual_size 2>&1'),
    ('fb stride/bpp', 'cat /sys/class/graphics/fb0/stride 2>&1; cat /sys/class/graphics/fb0/bits_per_pixel 2>&1'),
    ('fb mode', 'cat /sys/class/graphics/fb0/mode 2>&1'),
    ('cmdline', 'cat /proc/cmdline'),
    ('disp sys', 'cat /sys/class/disp/disp/attr/sys 2>&1 | head -20'),
    ('blocks', 'ls /sys/kernel/screen_update 2>&1'),
    ('lcdporch nandh', 'mkdir -p /tmp/ggm-h && mount -t ext4 -o ro,noload /dev/nandh /tmp/ggm-h '
                        '&& ls -la /tmp/ggm-h | head -20 && echo --- && cat /tmp/ggm-h/.lcdporch | head -5'),
    ('nande system', 'mkdir -p /tmp/ggm-e && mount -t ext4 -o ro,noload /dev/nande /tmp/ggm-e '
                      '&& ls -la /tmp/ggm-e && echo --- && ls -la /tmp/ggm-e/data 2>&1 | head -20'),
    ('init scripts', 'ls /etc/init.d/ 2>&1'),
    ('app start', 'grep -rn "app" /etc/init.d/ 2>/dev/null | head -20'),
]


def main():
    local_ip = subprocess.check_output(['powershell', '-NoProfile', '-Command', PS], text=True).strip()
    s = socket.socket(); s.bind((local_ip, 0)); s.settimeout(30)
    s.connect((DEVICE_IP, 22))
    t = paramiko.Transport(s); t.start_client(timeout=25); t.auth_none('root')
    print(f'[conn] {local_ip} -> {DEVICE_IP}\n', flush=True)

    def run(cmd, timeout=120):
        c = t.open_session(); c.settimeout(timeout); c.exec_command(cmd)
        out = c.makefile('rb').read(); c.makefile_stderr('rb').read()
        return c.recv_exit_status(), out.decode(errors='replace')

    for name, cmd in CMDS:
        rc, out = run(cmd)
        print(f'=== {name} (rc={rc}) ===')
        print(out.strip()[:1500])
        print()
    run('sync; umount /tmp/ggm-h 2>/dev/null; umount /tmp/ggm-e 2>/dev/null')
    t.close()


main()