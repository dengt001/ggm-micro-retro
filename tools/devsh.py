"""Run shell commands on the device (FEL recovery system) over SSH.

Usage:
  python tools/devsh.py "cmd1" "cmd2" ...

Local RNDIS IPv4 is discovered dynamically every run (it changes).
Output is ASCII only.
"""
import socket
import subprocess
import sys

import paramiko

DEVICE_IP = "169.254.215.100"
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
        c.makefile_stderr("rb").read()
        return c.recv_exit_status(), out.decode(errors="replace").strip()


def main():
    cmds = sys.argv[1:]
    if not cmds:
        raise SystemExit("need at least one command")
    d = Dev()
    for cmd in cmds:
        rc, out = d.run(cmd)
        print("=== [rc=%d] %s" % (rc, cmd), flush=True)
        print(out, flush=True)


if __name__ == "__main__":
    main()