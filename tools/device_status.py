# -*- coding: utf-8 -*-
"""Inspect current device state after an interrupted write run."""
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


print('mounts:', run("grep -E '^/dev/nand' /proc/mounts || echo none"))
print('\nlisting:')
print(run('ls -la /tmp/ggm-h 2>&1'))
print('\nhashes:')
print(run('cd /tmp/ggm-h 2>/dev/null && sha256sum ROM01 IMG01 ROM02 IMG02 ROM03 IMG03 ROM04 IMG04 ROM05 IMG05 ROM06 IMG06 2>&1'))
print('\nmarkers:', run('ls -a /tmp/ggm-h 2>/dev/null | grep -E "^\\.([1-7]|ROM|IMG)" | tr "\\n" " "'))
print('\ndf:', run('df -k /tmp/ggm-h 2>&1 | tail -2'))
print('\nprocesses:', run('ps | grep -E "dd|cp|mv" | grep -v grep || echo none'))
t.close()