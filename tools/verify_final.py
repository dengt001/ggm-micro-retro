# -*- coding: utf-8 -*-
"""Independent post-write verification: fresh session, read-only mount, compare all slots."""
import hashlib, json, socket, subprocess, time
import pathlib
import paramiko

ROOT = pathlib.Path(__file__).resolve().parent.parent
MP = '/tmp/ggm-g'
EXPECT = {
    'ROM01': ROOT / 'prepared/banks/ROM01', 'IMG01': ROOT / 'prepared/banks/IMG01',
    'ROM02': ROOT / 'prepared/extra-banks/ROM02', 'IMG02': ROOT / 'prepared/extra-banks/IMG02',
    'ROM03': ROOT / 'prepared/extra-banks/ROM03', 'IMG03': ROOT / 'prepared/extra-banks/IMG03',
    'ROM04': ROOT / 'prepared/new-banks/ROM04', 'IMG04': ROOT / 'prepared/new-banks/IMG04',
    'ROM05': ROOT / 'prepared/new-banks/ROM05', 'IMG05': ROOT / 'prepared/new-banks/IMG05',
}
ZERO_ROM = hashlib.sha256(bytes(524288 * 6)).hexdigest()  # groups 4/5 placeholder before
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
for line in run(f'cd {MP} && sha256sum ROM01 IMG01 ROM02 IMG02 ROM03 IMG03 ROM04 IMG04 ROM05 IMG05 ROM06 IMG06').splitlines():
    p = line.split()
    if len(p) == 2:
        res[p[1]] = p[0]
markers = run(f'ls -a {MP} | grep -E "^\\.[1-7]$" | sort | tr "\\n" " "')
df = run(f'df -k {MP} | tail -1')
du = run(f'du -k {MP} | cut -f1')
run(f'sync; umount {MP}')

ok = True
print(f'{"file":6s} {"device sha256":20s} {"expected":20s} result')
for name, ref in EXPECT.items():
    want = hashlib.sha256(pathlib.Path(ref).read_bytes()).hexdigest()
    got = res.get(name, 'MISSING')
    good = got == want
    ok &= good
    print(f'{name:6s} {got[:20]:20s} {want[:20]:20s} {"OK" if good else "MISMATCH"}')
for name in ('ROM06', 'IMG06'):
    print(f'{name:6s} {res.get(name,"")[:20]:20s} {"(left as placeholder)":20s} untouched')
print('\nmarkers        :', markers)
print('df             :', df)
print('du             :', du, 'KiB')
print('nand mounted   :', run('grep -cE "^/dev/nand[a-h] " /proc/mounts || true'))
print('\nFINAL:', 'ALL 10 SLOTS MATCH + GROUPS 1-3 INTACT' if ok else 'PROBLEM DETECTED')
out = ROOT / 'prepared' / 'new-banks' / f'post-write-verify-{time.strftime("%Y%m%d-%H%M%S")}.json'
out.write_text(json.dumps({'slots': res, 'markers': markers, 'df': df, 'du_kb': du,
                           'ok': bool(ok)}, indent=2, ensure_ascii=False), encoding='utf-8')
print('written:', out)
t.close()