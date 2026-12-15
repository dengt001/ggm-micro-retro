# -*- coding: utf-8 -*-
"""Check whether a dd is stuck on the device."""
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
    c = t.open_session(); c.settimeout(60); c.exec_command(cmd)
    out = c.makefile('rb').read().decode(errors='replace'); c.makefile_stderr('rb').read()
    c.recv_exit_status(); return out.strip()


print('ps:', run('ps | grep -v grep | grep -E "dd|cat" || echo none'))
print('tmp allocated:', run('du -k /tmp/ggm-h/.ROM04.tmp 2>&1'))
print('tmp size:', run('stat -c "%s %b" /tmp/ggm-h/.ROM04.tmp 2>&1'))
t.close()