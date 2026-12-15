# -*- coding: utf-8 -*-
"""Unmount leftover ggm-h / ggm-e mounts left behind by an aborted run (read-only cleanup)."""
import socket, subprocess
import paramiko

PS = ("$a=Get-NetAdapter | Where-Object {$_.InterfaceDescription -match "
      "'Remote NDIS based Internet Sharing Device' -and $_.Status -eq 'Up'}; "
      "if (@($a).Count -ne 1) { exit 1 }; "
      "(Get-NetIPAddress -InterfaceIndex $a.ifIndex -AddressFamily IPv4 | "
      "Where-Object IPAddress -like '169.254.*' | Select-Object -First 1 -ExpandProperty IPAddress)")
local_ip = subprocess.check_output(['powershell', '-NoProfile', '-Command', PS], text=True).strip()
s = socket.socket(); s.bind((local_ip, 0)); s.settimeout(30); s.connect(('169.254.215.100', 22))
t = paramiko.Transport(s); t.start_client(timeout=25); t.auth_none('root')


def run(cmd):
    c = t.open_session(); c.settimeout(120); c.exec_command(cmd)
    out = c.makefile('rb').read().decode(errors='replace'); c.makefile_stderr('rb').read()
    c.recv_exit_status(); return out.strip()


print('before:', run("grep -E '^/dev/nand' /proc/mounts || echo none"))
print(run('sync'))
print(run('umount /tmp/ggm-e 2>/dev/null; umount /tmp/ggm-h 2>/dev/null; echo umount-done'))
print('after :', run("grep -E '^/dev/nand' /proc/mounts || echo none"))
print('leftover temp files:', run('ls -la /tmp/ggm-h 2>&1 | head -3'))
t.close()