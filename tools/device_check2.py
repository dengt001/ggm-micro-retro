# -*- coding: utf-8 -*-
"""Second read-only pass: exact space accounting, placeholder identity, group1-3 re-verify."""
import hashlib, pathlib, socket, subprocess
import paramiko

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEVICE_IP = '169.254.215.100'

PS = ("$a=Get-NetAdapter | Where-Object {$_.InterfaceDescription -match "
      "'Remote NDIS based Internet Sharing Device' -and $_.Status -eq 'Up'}; "
      "if (@($a).Count -ne 1) { exit 1 }; "
      "(Get-NetIPAddress -InterfaceIndex $a.ifIndex -AddressFamily IPv4 | "
      "Where-Object IPAddress -like '169.254.*' | Select-Object -First 1 -ExpandProperty IPAddress)")

local_ip = subprocess.check_output(['powershell', '-NoProfile', '-Command', PS], text=True).strip()
s = socket.socket(); s.bind((local_ip, 0)); s.settimeout(30); s.connect((DEVICE_IP, 22))
t = paramiko.Transport(s); t.start_client(timeout=25); t.auth_none('root')


def run(cmd):
    c = t.open_session(); c.settimeout(300); c.exec_command(cmd)
    out = c.makefile().read().decode(errors='replace')
    c.makefile_stderr().read()
    c.recv_exit_status()
    return out.strip()


print('zero-hash of 3MiB:', hashlib.sha256(bytes(3145728)).hexdigest())
print('zero-hash of 235277:', hashlib.sha256(bytes(235277)).hexdigest())

run('mkdir -p /tmp/ggm-h && mount -t ext4 -o ro,noload /dev/nandh /tmp/ggm-h')
print('\n=== du (allocated KiB) ===')
print(run('cd /tmp/ggm-h && du -ak . | sort -n'))
print('\n=== full hashes of every file ===')
print(run('cd /tmp/ggm-h && sha256sum ROM0* IMG0* 2>/dev/null'))
print('\n=== link counts ===')
print(run('cd /tmp/ggm-h && ls -l ROM0* IMG0*'))
print('\n=== df / stat ===')
print(run('df -k /tmp/ggm-h; stat -f -c "bsize=%S blocks=%b free=%f avail=%a" /tmp/ggm-h'))
print('\n=== first bytes of ROM04 (is it zstd or filler?) ===')
print(run('xxd -l 64 /tmp/ggm-h/ROM04'))
print('\n=== first bytes of IMG04 ===')
print(run('xxd -l 32 /tmp/ggm-h/IMG04'))
print('\n=== group1-3 hashes (fresh) ===')
dev1_3 = run('cd /tmp/ggm-h && sha256sum ROM01 IMG01 ROM02 IMG02 ROM03 IMG03')
print(dev1_3)
run('sync; umount /tmp/ggm-h')

print('\n=== reserved blocks ===')
print(run('dumpe2fs -h /dev/nandh 2>/dev/null | grep -iE "reserved block count|block count|free blocks|block size|inode count|free inodes"'))

print('\n=== compare with local ===')
pairs = [('ROM01', 'prepared/banks'), ('IMG01', 'prepared/banks'),
         ('ROM02', 'prepared/extra-banks'), ('IMG02', 'prepared/extra-banks'),
         ('ROM03', 'prepared/extra-banks'), ('IMG03', 'prepared/extra-banks')]
device = {}
for line in dev1_3.splitlines():
    p = line.split()
    if len(p) == 2:
        device[p[1]] = p[0]
allok = True
for name, sub in pairs:
    local = hashlib.sha256((ROOT / sub / name).read_bytes()).hexdigest()
    got = device.get(name, '')
    ok = got == local
    allok &= ok
    print(f'{name}: {"MATCH" if ok else "MISMATCH"}  device={got[:20]} local={local[:20]}')
print('GROUP 1-3 CHECK:', 'ALL MATCH' if allok else 'PROBLEM')
t.close()