# -*- coding: utf-8 -*-
"""Probe device toolbox capabilities (read-only)."""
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
    out = c.makefile().read().decode(errors='replace'); c.makefile_stderr().read()
    c.recv_exit_status(); return out.strip()


for cmd in ['dd --version 2>&1 | head -1', 'dd --help 2>&1 | grep -o "sparse" | head -1',
            'sha256sum --version 2>&1 | head -1', 'which zstd zstdcat python3 busybox 2>&1',
            'df -h /var/volatile /tmp 2>&1', 'free -m 2>&1',
            'echo test | dd of=/tmp/ggm_sparse_test bs=4096 conv=sparse 2>&1 && sha256sum /tmp/ggm_sparse_test && rm -f /tmp/ggm_sparse_test && echo SPARSE_OK']:
    print(f'$ {cmd}\n{run(cmd)}\n')
t.close()