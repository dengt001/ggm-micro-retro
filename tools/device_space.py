# -*- coding: utf-8 -*-
"""Read-only free-space check on nandh and nande (no writes)."""
import socket, subprocess
import paramiko

PS = ("$a=Get-NetAdapter | Where-Object {$_.InterfaceDescription -match "
      "'Remote NDIS based Internet Sharing Device' -and $_.Status -eq 'Up'}; "
      "if (@($a).Count -ne 1) { exit 1 }; "
      "(Get-NetIPAddress -InterfaceIndex $a.ifIndex -AddressFamily IPv4 | "
      "Where-Object IPAddress -like '169.254.*' | Select-Object -First 1 -ExpandProperty IPAddress)")
local_ip = subprocess.check_output(['powershell', '-NoProfile', '-Command', PS], text=True).strip()
s = socket.socket(); s.bind((local_ip, 0)); s.settimeout(20); s.connect(('169.254.215.100', 22))
t = paramiko.Transport(s); t.start_client(timeout=20); t.auth_none('root')


def run(cmd):
    c = t.open_session(); c.settimeout(120); c.exec_command(cmd)
    out = c.makefile('rb').read().decode(errors='replace'); c.makefile_stderr('rb').read()
    c.recv_exit_status(); return out.strip()


print('mounts:', run("grep -E '^/dev/nand' /proc/mounts || echo none"))
run('mkdir -p /tmp/ggm-h && mount -t ext4 -o ro,noload /dev/nandh /tmp/ggm-h')
print('\n--- nandh (groups 1-6, markers) ---')
print(run('df -k /tmp/ggm-h | tail -1'))
print(run('du -sk /tmp/ggm-h'))
print(run('cd /tmp/ggm-h && du -ak ROM0* IMG0* 2>/dev/null'))
run('sync; umount /tmp/ggm-h')

run('mkdir -p /tmp/ggm-e && mount -t ext4 -o ro,noload /dev/nande /tmp/ggm-e')
print('\n--- nande (group 7 slot + system) ---')
print(run('df -k /tmp/ggm-e | tail -1'))
print(run('du -sk /tmp/ggm-e'))
print(run('cd /tmp/ggm-e && ls -la; du -ak * 2>/dev/null | sort -n | tail -8'))
run('sync; umount /tmp/ggm-e')
print('\nmounts after:', run("grep -cE '^/dev/nand[a-h] ' /proc/mounts || true"))
t.close()