# -*- coding: utf-8 -*-
"""Fresh-session read-only verification of all 12 slots against prepared/replan."""
import hashlib, json, socket, subprocess, time
import pathlib
import paramiko

ROOT = pathlib.Path(__file__).resolve().parent.parent
MP = '/tmp/ggm-g'
SRC = ROOT / 'prepared' / 'replan'
NAMES = [f'{p}{i:02d}' for p in ('ROM', 'IMG') for i in range(1, 7)]

PS = ("$a=Get-NetAdapter | Where-Object {$_.InterfaceDescription -match "
      "'Remote NDIS based Internet Sharing Device' -and $_.Status -eq 'Up'}; "
      "if (@($a).Count -ne 1) { exit 1 }; "
      "(Get-NetIPAddress -InterfaceIndex $a.ifIndex -AddressFamily IPv4 | "
      "Where-Object IPAddress -like '169.254.*' | Select-Object -First 1 -ExpandProperty IPAddress)")
local_ip = subprocess.check_output(['powershell', '-NoProfile', '-Command', PS], text=True).strip()
s = socket.socket(); s.bind((local_ip, 0)); s.settimeout(30); s.connect(('169.254.215.100', 22))
t = paramiko.Transport(s); t.start_client(timeout=25); t.auth_none('root')


def run(cmd):
    c = t.open_session(); c.settimeout(180); c.exec_command(cmd)
    out = c.makefile('rb').read().decode(errors='replace'); c.makefile_stderr('rb').read()
    c.recv_exit_status(); return out.strip()


assert run('grep -cE "^/dev/nand[a-h] " /proc/mounts || true').strip() in ('0', ''), 'nand mounted'
run(f'mkdir -p {MP} && mount -t ext4 -o ro,noload /dev/nandh {MP}')
res = {}
for line in run(f'cd {MP} && sha256sum ' + ' '.join(NAMES)).splitlines():
    p = line.split()
    if len(p) == 2:
        res[p[1]] = p[0]
markers = run(f'ls -a {MP} | grep -E "^\\.[1-7]$" | sort | tr "\\n" " "')
stray = run(f'ls -a {MP} | grep -E "^\\.(ROM|IMG)" | tr "\\n" " "')
df = run(f'df -k {MP} | tail -1')
du = run(f'du -sk {MP} | cut -f1')
run(f'sync; umount {MP}')

ok = True
print(f'{"file":6s} {"device":18s} {"expected":18s} result')
for n in NAMES:
    want = hashlib.sha256((SRC / n).read_bytes()).hexdigest()
    got = res.get(n, 'MISSING')
    good = got == want
    ok &= good
    print(f'{n:6s} {got[:18]:18s} {want[:18]:18s} {"OK" if good else "MISMATCH"}')
print('\nmarkers :', markers)
print('stray temp files:', stray if stray else 'none')
print('df      :', df)
print('du      :', du, 'KiB')
print('mounted :', run('grep -cE "^/dev/nand[a-h] " /proc/mounts || true'))
print('\nFINAL:', 'ALL 12 SLOTS MATCH' if ok else 'PROBLEM')
out = ROOT / 'prepared' / 'replan' / f'post-write-verify-{time.strftime("%Y%m%d-%H%M%S")}.json'
out.write_text(json.dumps({'slots': res, 'markers': markers, 'df': df, 'du_kb': du,
                           'ok': bool(ok)}, indent=2, ensure_ascii=False), encoding='utf-8')
print('written:', out)
t.close()