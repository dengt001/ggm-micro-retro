# -*- coding: utf-8 -*-
"""Wait for the FEL-booted recovery environment: RNDIS adapter up + SSH reachable."""
import socket, subprocess, sys, time

DEVICE_IP = '169.254.215.100'
PS_ADAPTER = ("$a=Get-NetAdapter | Where-Object {$_.InterfaceDescription -match "
              "'Remote NDIS based Internet Sharing Device' -and $_.Status -eq 'Up'}; "
              "if (@($a).Count -ne 1) { exit 1 }; "
              "(Get-NetIPAddress -InterfaceIndex $a.ifIndex -AddressFamily IPv4 | "
              "Where-Object IPAddress -like '169.254.*' | Select-Object -First 1 "
              "-ExpandProperty IPAddress)")


def adapter_ip():
    try:
        return subprocess.check_output(['powershell', '-NoProfile', '-Command', PS_ADAPTER],
                                       text=True, stderr=subprocess.DEVNULL).strip()
    except subprocess.CalledProcessError:
        return ''


def ssh_open(ip):
    s = socket.socket()
    s.settimeout(3)
    try:
        s.bind((ip, 0))
        s.connect((DEVICE_IP, 22))
        return True
    except OSError:
        return False
    finally:
        s.close()


deadline = time.time() + 120
last = ''
while time.time() < deadline:
    ip = adapter_ip()
    if ip and ip != last:
        print(f'RNDIS adapter address: {ip}', flush=True)
        last = ip
    if ip and ssh_open(ip):
        print(f'SSH is up on {DEVICE_IP}:22 (local {ip})', flush=True)
        sys.exit(0)
    time.sleep(3)
print('TIMEOUT: recovery environment did not appear within 120s', flush=True)
sys.exit(1)