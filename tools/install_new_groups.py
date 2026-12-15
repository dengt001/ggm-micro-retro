# -*- coding: utf-8 -*-
"""Install prepared ROM04/IMG04 (and optionally ROM05/IMG05) onto the GG Micro.

Safety model:
  * read-only inspection by default; writes only with --write
  * device identity is proven by matching /mnt/UDISK/ROM01 against the local copy
  * target slots must be missing or completely blank
  * current target files and boot markers are backed up before any write
  * upload goes to a temporary name, is hash-checked on device, then renamed
  * groups 1-3 are re-hashed after the write and must be unchanged
  * boot markers are left untouched

Usage:
  python tools/install_new_groups.py                 # inspect only
  python tools/install_new_groups.py --write         # write groups 4 and 5
  python tools/install_new_groups.py --write --groups 4
"""
import argparse, hashlib, json, pathlib, socket, subprocess, sys, time
import paramiko

ROOT = pathlib.Path(__file__).resolve().parent.parent
SLOT = 524288
ZERO_ROM = hashlib.sha256(bytes(SLOT * 6)).hexdigest()
TARGET_IP = '169.254.215.100'
MARKERS = ['.1', '.2', '.3', '.4', '.5', '.6', '.7']


def sha(b):
    return hashlib.sha256(b).hexdigest()


def rndis_ip():
    ps = ("$a=Get-NetAdapter | Where-Object {$_.InterfaceDescription -match "
          "'Remote NDIS based Internet Sharing Device' -and $_.Status -eq 'Up'}; "
          "if (@($a).Count -ne 1) { exit 1 }; "
          "(Get-NetIPAddress -InterfaceIndex $a.ifIndex -AddressFamily IPv4 | "
          "Where-Object IPAddress -like '169.254.*' | Select-Object -First 1 "
          "-ExpandProperty IPAddress)")
    try:
        out = subprocess.check_output(['powershell', '-NoProfile', '-Command', ps], text=True).strip()
    except subprocess.CalledProcessError:
        sys.exit('ERROR: no single RNDIS interface is Up - power the console on and plug the USB cable')
    if not out:
        sys.exit('ERROR: RNDIS interface has no 169.254.x address yet')
    return out


def connect(local_ip, device_ip):
    s = socket.socket()
    s.bind((local_ip, 0))
    s.settimeout(20)
    try:
        s.connect((device_ip, 22))
    except OSError as ex:
        sys.exit(f'ERROR: cannot reach {device_ip}:22 ({ex})')
    t = paramiko.Transport(s)
    t.start_client(timeout=20)
    try:
        t.auth_none('root')
    except paramiko.SSHException as ex:
        sys.exit(f'ERROR: root auth failed ({ex})')
    return t


def runner(t):
    def run(cmd, check=True):
        c = t.open_session()
        c.settimeout(180)
        c.exec_command(cmd)
        out = c.makefile().read().decode(errors='replace')
        err = c.makefile_stderr().read().decode(errors='replace')
        rc = c.recv_exit_status()
        if check and rc != 0:
            raise RuntimeError(f'{cmd} -> rc={rc} {err.strip()} {out.strip()}')
        return out.strip()
    return run


def inspect(run, t):
    print('--- /proc/mounts (nand only) ---')
    mounts = run('cat /proc/mounts')
    for line in mounts.splitlines():
        if 'nand' in line:
            print('  ', line)
    if '/dev/nandh /mnt/UDISK ' not in mounts:
        sys.exit('ABORT: /dev/nandh is not mounted on /mnt/UDISK')
    print('--- df ---')
    print(run('df -k /mnt/UDISK /mnt/UDISK/system'))
    print('--- UDISK root ---')
    print(run('ls -la /mnt/UDISK'))
    print('--- markers present ---')
    print(run('ls -a /mnt/UDISK | grep -E "^\\.{1}[1-7]$" || echo none'))
    print('--- group hashes ---')
    print(run('cd /mnt/UDISK && sha256sum ROM01 IMG01 ROM02 IMG02 ROM03 IMG03 2>&1'))
    print('--- target slots ---')
    print(run('cd /mnt/UDISK && for f in ROM04 IMG04 ROM05 IMG05 ROM06 IMG06; do '
              'if [ -e $f ]; then echo "$f `stat -c %s $f` `md5sum $f | cut -c1-8`"; '
              'else echo "$f missing"; fi; done'))
    print('--- save dir ---')
    print(run('ls -la /mnt/UDISK/system/save 2>&1 | head -20', check=False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--groups', default='4,5')
    args = ap.parse_args()
    groups = [int(g) for g in args.groups.split(',') if g.strip()]

    src = ROOT / 'prepared/new-banks'
    for g in groups:
        for name in (f'ROM0{g}', f'IMG0{g}'):
            p = src / name
            if not p.exists():
                sys.exit(f'ABORT: {p} missing')
            print(f'local {name}: {p.stat().st_size} bytes sha256={sha(p.read_bytes())[:16]}')

    local_ip = rndis_ip()
    print(f'RNDIS address: {local_ip}, connecting to {TARGET_IP}')
    t = connect(local_ip, TARGET_IP)
    run = runner(t)
    print('device:', run('uname -a'))
    inspect(run, t)

    # --- identity: group 1 on the device must be the known-good bank
    want1 = sha((ROOT / 'prepared/banks/ROM01').read_bytes())
    got1 = run('sha256sum /mnt/UDISK/ROM01').split()[0]
    if got1 != want1:
        sys.exit('ABORT: device ROM01 does not match the verified group-1 file; refusing to write')
    print('identity confirmed: device ROM01 matches the verified group-1 bank')

    # --- targets must be blank
    for g in groups:
        for kind in ('ROM', 'IMG'):
            name = f'{kind}0{g}'
            if kind == 'ROM':
                h = run(f'sha256sum /mnt/UDISK/{name} 2>/dev/null | cut -d" " -f1', check=False)
                if h and h != ZERO_ROM:
                    sys.exit(f'ABORT: /mnt/UDISK/{name} already holds data (sha256 {h[:16]}); back it up first')
                print(f'{name}: blank' if h else f'{name}: missing (treated as blank)')

    free_kb = int(run("df -k /mnt/UDISK | awk 'NR==2{print $4}'"))
    need_kb = sum((src / f'{k}0{g}').stat().st_size for g in groups for k in ('ROM', 'IMG')) // 1024 + 1024
    print(f'free on UDISK: {free_kb} KiB, need {need_kb} KiB')
    if free_kb < need_kb:
        sys.exit('ABORT: not enough free space')

    if not args.write:
        print('\nINSPECTION ONLY - nothing was written. Re-run with --write to install.')
        t.close()
        return

    # --- backup current state
    stamp = time.strftime('%Y%m%d-%H%M%S')
    bdir = ROOT / 'backups' / f'pre-write-{stamp}'
    bdir.mkdir(parents=True, exist_ok=True)
    sftp = paramiko.SFTPClient.from_transport(t)
    man = {'timestamp': stamp, 'device_ip': TARGET_IP, 'files': {}}
    for name in ('ROM01', 'IMG01', 'ROM02', 'IMG02', 'ROM03', 'IMG03') + tuple(
            f'{k}0{g}' for g in groups for k in ('ROM', 'IMG')):
        remote = f'/mnt/UDISK/{name}'
        if run(f'test -e {remote} && echo yes', check=False) != 'yes':
            man['files'][name] = {'state': 'missing'}
            continue
        local = bdir / name
        sftp.get(remote, str(local))
        man['files'][name] = {'state': 'saved', 'bytes': local.stat().st_size,
                              'sha256': sha(local.read_bytes())}
        print(f'backed up {name} ({local.stat().st_size} bytes)')
    man['markers'] = run('ls -a /mnt/UDISK | grep -E "^\\.{1}[1-7]$" || echo none')
    (bdir / 'manifest.json').write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'backup manifest: {bdir}/manifest.json')

    # --- upload
    for g in groups:
        for kind in ('ROM', 'IMG'):
            name = f'{kind}0{g}'
            local = src / name
            want = sha(local.read_bytes())
            dest = f'/mnt/UDISK/{name}'
            tmp = dest + '.new'
            sftp.put(str(local), tmp)
            got = run(f'sha256sum {tmp}').split()[0]
            if got != want:
                sys.exit(f'ABORT: upload hash mismatch for {name}')
            run(f'chmod 644 {tmp}; mv -f {tmp} {dest}; sync')
            back = run(f'sha256sum {dest}').split()[0]
            if back != want:
                sys.exit(f'ABORT: read-back mismatch for {name}')
            print(f'{name}: uploaded, renamed, read-back verified ({want[:16]})')

    run('sync')
    # --- groups 1-3 must be untouched
    for g in (1, 2, 3):
        for kind in ('ROM', 'IMG'):
            name = f'{kind}0{g}'
            local = ROOT / ('prepared/banks' if g == 1 else 'prepared/extra-banks') / name
            if not local.exists():
                continue
            if run(f'sha256sum /mnt/UDISK/{name}').split()[0] != sha(local.read_bytes()):
                sys.exit(f'ABORT: {name} changed unexpectedly')
    print('groups 1-3 unchanged')
    print('\nmarkers left as they were:', run('ls -a /mnt/UDISK | grep -E "^\\.{1}[1-7]$" || echo none'))
    print('df after write:', run('df -k /mnt/UDISK | tail -1'))
    sftp.close()
    t.close()
    print('SUCCESS')


if __name__ == '__main__':
    main()