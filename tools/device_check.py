# -*- coding: utf-8 -*-
"""Read-only device inspection in the FEL RAM recovery environment. Writes nothing."""
import hashlib, pathlib, socket, subprocess, sys
import paramiko

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEVICE_IP = '169.254.215.100'
ZERO = hashlib.sha256(bytes(524288 * 6)).hexdigest()

PS = ("$a=Get-NetAdapter | Where-Object {$_.InterfaceDescription -match "
      "'Remote NDIS based Internet Sharing Device' -and $_.Status -eq 'Up'}; "
      "if (@($a).Count -ne 1) { exit 1 }; "
      "(Get-NetIPAddress -InterfaceIndex $a.ifIndex -AddressFamily IPv4 | "
      "Where-Object IPAddress -like '169.254.*' | Select-Object -First 1 -ExpandProperty IPAddress)")


def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


local_ip = subprocess.check_output(['powershell', '-NoProfile', '-Command', PS], text=True).strip()
print(f'local RNDIS {local_ip} -> device {DEVICE_IP}')
s = socket.socket(); s.bind((local_ip, 0)); s.settimeout(30)
s.connect((DEVICE_IP, 22))
t = paramiko.Transport(s); t.start_client(timeout=25); t.auth_none('root')


def run(cmd, check=True):
    c = t.open_session(); c.settimeout(300); c.exec_command(cmd)
    out = c.makefile().read().decode(errors='replace')
    err = c.makefile_stderr().read().decode(errors='replace')
    rc = c.recv_exit_status()
    if check and rc != 0:
        print(f'!! {cmd} -> rc={rc} {err.strip()} {out.strip()}')
    return out.strip()


print('\n=== kernel / cmdline ===')
print(run('uname -a'))
print(run('cat /proc/cmdline'))
print('\n=== /proc/partitions ===')
print(run('cat /proc/partitions'))
print('\n=== /proc/mounts ===')
print(run('cat /proc/mounts'))

mounted = run("grep -E '^/dev/nand[a-h] ' /proc/mounts || true")
print('\nnand mounts before we touch anything:', mounted if mounted else 'none')

print('\n=== mount nandh read-only (-o ro,noload) ===')
run('mkdir -p /tmp/ggm-h && mount -t ext4 -o ro,noload /dev/nandh /tmp/ggm-h')
print(run('mount | grep ggm-h'))
print('\n--- /mnt root listing ---')
print(run('ls -la /tmp/ggm-h'))
print('\n--- df ---')
print(run('df -k /tmp/ggm-h'))
print('\n--- markers ---')
print(run('ls -a /tmp/ggm-h | grep -E "^\\.{1}[1-7]$" || echo "no marker"'))
print('\n--- hashes of group 1-3 ---')
print(run('cd /tmp/ggm-h && sha256sum ROM01 IMG01 ROM02 IMG02 ROM03 IMG03'))
print('\n--- target slots / other groups ---')
print(run('cd /tmp/ggm-h && for f in ROM04 IMG04 ROM05 IMG05 ROM06 IMG06 ROM07 IMG07; do '
          'if [ -e $f ]; then echo "$f size=$(stat -c %s $f) sha=$(sha256sum $f | cut -c1-16)"; '
          'else echo "$f MISSING"; fi; done'))

print('\n=== mount nande read-only for layout check ===')
run('mkdir -p /tmp/ggm-e && mount -t ext4 -o ro,noload /dev/nande /tmp/ggm-e')
print(run('ls -la /tmp/ggm-e'))
print('\n--- save dir ---')
print(run('ls -la /tmp/ggm-e/save 2>&1 | head -20', check=False))

run('sync; umount /tmp/ggm-e; umount /tmp/ggm-h')
print('\nnand mounts after inspection:', run("grep -E '^/dev/nand[a-h] ' /proc/mounts || echo none"))

print('\n=== compare with local verified files ===')
pairs = [('ROM01', 'prepared/banks'), ('IMG01', 'prepared/banks'),
         ('ROM02', 'prepared/extra-banks'), ('IMG02', 'prepared/extra-banks'),
         ('ROM03', 'prepared/extra-banks'), ('IMG03', 'prepared/extra-banks')]
device = {}
for line in run('cd /tmp/ggm-h && sha256sum ROM01 IMG01 ROM02 IMG02 ROM03 IMG03', check=False).splitlines():
    parts = line.split()
    if len(parts) == 2:
        device[parts[1]] = parts[0]
for name, sub in pairs:
    local = sha(ROOT / sub / name)
    got = device.get(name)
    print(f'{name}: local {local[:16]}  device {got[:16] if got else "N/A"}  ->',
          'MATCH' if got == local else 'MISMATCH')

t.close()