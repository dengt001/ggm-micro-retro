# -*- coding: utf-8 -*-
"""Write the SMS test bank into group 5 only (ROM05 / IMG05) - touch nothing else.

Usage: python tools/write_sms_test.py [--write]
"""
import hashlib, json, socket, subprocess, sys, time
import pathlib
import paramiko
import zstandard

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEVICE_IP = '169.254.215.100'
MP = '/tmp/ggm-h'
SLOT = 524288
BS = 4096
SRC = ROOT / 'prepared' / 'sms-test'
NAMES = [f'{p}{i:02d}' for p in ('ROM', 'IMG') for i in range(1, 7)]

PS = ("$a=Get-NetAdapter | Where-Object {$_.InterfaceDescription -match "
      "'Remote NDIS based Internet Sharing Device' -and $_.Status -eq 'Up'}; "
      "if (@($a).Count -ne 1) { exit 1 }; "
      "(Get-NetIPAddress -InterfaceIndex $a.ifIndex -AddressFamily IPv4 | "
      "Where-Object IPAddress -like '169.254.*' | Select-Object -First 1 -ExpandProperty IPAddress)")


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


class Dev:
    def __init__(self):
        local_ip = subprocess.check_output(
            ['powershell', '-NoProfile', '-Command', PS], text=True).strip()
        s = socket.socket(); s.bind((local_ip, 0)); s.settimeout(30)
        s.connect((DEVICE_IP, 22))
        self.t = paramiko.Transport(s); self.t.start_client(timeout=25)
        self.t.auth_none('root')
        print(f'[conn] local {local_ip} -> {DEVICE_IP}', flush=True)

    def run(self, cmd, timeout=600):
        c = self.t.open_session(); c.settimeout(timeout); c.exec_command(cmd)
        out = c.makefile('rb').read(); c.makefile_stderr('rb').read()
        return c.recv_exit_status(), out.decode(errors='replace').strip()

    def must(self, cmd, timeout=600):
        rc, out = self.run(cmd, timeout)
        if rc != 0:
            raise SystemExit(f'ABORT: rc={rc}: {cmd}\n{out}')
        return out

    def push(self, target, data, bs=BS, seek_blocks=0, timeout=900):
        cmd = f'dd of={target} bs={bs} seek={seek_blocks} conv=notrunc 2>/dev/null'
        c = self.t.open_session(); c.settimeout(timeout); c.exec_command(cmd)
        stdin = c.makefile('wb')
        stdin.write(data); stdin.flush(); stdin.close()
        c.shutdown_write()
        rc = c.recv_exit_status()
        c.makefile('rb').read(); c.makefile_stderr('rb').read()
        if rc != 0:
            raise SystemExit(f'ABORT: dd into {target} rc={rc}')

    def pull_stream(self, cmd, timeout=1800):
        c = self.t.open_session(); c.settimeout(timeout); c.exec_command(cmd)
        data = c.makefile('rb').read(); c.recv_exit_status()
        c.makefile_stderr('rb').read()
        return data

    def close(self):
        self.t.close()


def slot_chunks(path):
    raw = pathlib.Path(path).read_bytes()
    assert len(raw) == SLOT * 6, f'{path}: size {len(raw)}'
    out = []
    for i in range(6):
        slot = raw[i * SLOT:(i + 1) * SLOT]
        dobj = zstandard.ZstdDecompressor().decompressobj()
        dobj.decompress(slot)
        n = len(slot) - len(dobj.unused_data)
        if n == 0:
            continue
        out.append((i * SLOT // BS, slot[:n] + bytes((-n) % BS), n))
    return raw, out


def inventory(dev):
    st = {'markers': dev.must(f'ls -a {MP} | grep -E "^\\.[1-7]$" | sort | tr "\\n" " "') or '',
          'lcdporch': dev.must(f'sha256sum {MP}/.lcdporch').split()[0],
          'df': dev.must(f'df -k {MP} | tail -1'),
          'du': dev.must(f'du -sk {MP}').split('\t')[0]}
    for n in NAMES:
        rc, out = dev.run(f'[ -e {MP}/{n} ] && sha256sum {MP}/{n}')
        st[n] = out.split()[0] if out else 'MISSING'
    return st


def main():
    global SRC
    if '--src' in sys.argv:
        SRC = ROOT / 'prepared' / sys.argv[sys.argv.index('--src') + 1]
    write_mode = '--write' in sys.argv
    dev = Dev()

    print('\n=== stage 0: environment ===', flush=True)
    for line in dev.must('cat /proc/mounts').splitlines():
        if line.startswith('/dev/nand'):
            if 'ggm-h' in line:
                print(f'cleaning leftover mount: {line}', flush=True)
                dev.must(f'sync; umount {MP}')
            else:
                raise SystemExit(f'ABORT: nand mounted unexpectedly: {line}')
    print('no nand partition mounted: OK', flush=True)

    print('\n=== stage 1: read-only inventory ===', flush=True)
    dev.must(f'mkdir -p {MP} && mount -t ext4 -o ro,noload /dev/nandh {MP}')
    pre = inventory(dev)
    print('markers   :', repr(pre['markers']))
    print('df        :', pre['df'])
    print('du        :', pre['du'], 'KiB')
    print('slots:')
    for n in NAMES:
        print(f'  {n}: {pre[n]}')
    dev.must(f'sync; umount {MP}')

    if not write_mode:
        print('\nCHECK ONLY. no writes.', flush=True)
        dev.close(); return

    print('\n=== stage 2: full partition backup ===', flush=True)
    stamp = time.strftime('%Y%m%d-%H%M%S')
    bdir = ROOT / 'backups' / f'sms-test-pre-{stamp}'
    bdir.mkdir(parents=True, exist_ok=False)
    t0 = time.time()
    img = dev.pull_stream('dd if=/dev/nandh bs=65536 2>/dev/null')
    print(f'  downloaded {len(img)} B in {time.time()-t0:.0f}s', flush=True)
    (bdir / 'nandh.img').write_bytes(img)
    local_sha = sha_bytes(img)
    dev_sha = dev.must('sha256sum /dev/nandh').split()[0]
    print(f'  local  sha {local_sha}', flush=True)
    print(f'  device sha {dev_sha}', flush=True)
    if local_sha != dev_sha:
        raise SystemExit('ABORT: backup image does not match the device, no writes done')
    print('  backup verified byte-identical', flush=True)
    (bdir / 'manifest.json').write_text(json.dumps(
        {'created': stamp, 'purpose': 'pre SMS test bank (group 5 only)',
         'partition': '/dev/nandh', 'image': 'nandh.img', 'image_size': len(img),
         'image_sha256': local_sha, 'pre_state': pre,
         'restore': 'dd if=nandh.img of=/dev/nandh bs=65536  (full partition)',
         'group5_restore': 'prepared/replan/ROM05 + IMG05 (byte exact)'},
        indent=2, ensure_ascii=False), encoding='utf-8')

    print('\n=== stage 3: write ROM05 / IMG05 ===', flush=True)
    dev.must(f'mount -t ext4 /dev/nandh {MP}')
    recheck = inventory(dev)
    for n in NAMES:
        if recheck[n] != pre[n]:
            raise SystemExit(f'ABORT: {n} changed after rw mount')
    if recheck['markers'] != pre['markers'] or recheck['lcdporch'] != pre['lcdporch']:
        raise SystemExit('ABORT: markers changed after rw mount')
    print('baseline re-verified after rw mount: OK', flush=True)

    raw, chunks = slot_chunks(SRC / 'ROM05')
    want_rom = sha_bytes(raw)
    want_img = sha_bytes((SRC / 'IMG05').read_bytes())
    need_kb = sum(len(c[1]) for c in chunks) // 1024 + 300
    free_kb = int(dev.must(f'df -k {MP} | tail -1 | tr -s " " | cut -d" " -f4'))
    print(f'payload {need_kb-300} KiB, free {free_kb} KiB', flush=True)
    if free_kb < need_kb:
        raise SystemExit(f'ABORT: needs {need_kb} KiB, only {free_kb} free')

    tmp_rom = f'{MP}/.ROM05.tmp'
    dev.must(f': > {tmp_rom}; dd if=/dev/zero of={tmp_rom} bs={BS} count=0 seek={SLOT*6//BS}')
    for seek_blocks, chunk, n in chunks:
        dev.push(tmp_rom, chunk, bs=BS, seek_blocks=seek_blocks)
    h = dev.must(f'sha256sum {tmp_rom}').split()[0]
    if h != want_rom:
        raise SystemExit(f'ABORT: temp ROM05 hash mismatch {h} != {want_rom}')
    print(f'  ROM05 temp OK {h[:16]}', flush=True)

    tmp_img = f'{MP}/.IMG05.tmp'
    dev.must(f': > {tmp_img}')
    dev.push(tmp_img, (SRC / 'IMG05').read_bytes(), bs=BS)
    h2 = dev.must(f'sha256sum {tmp_img}').split()[0]
    if h2 != want_img:
        raise SystemExit(f'ABORT: temp IMG05 hash mismatch {h2} != {want_img}')
    print(f'  IMG05 temp OK {h2[:16]}', flush=True)

    dev.must(f'mv {tmp_rom} {MP}/ROM05 && mv {tmp_img} {MP}/IMG05')
    dev.must('sync; sleep 1')
    r1 = dev.must(f'sha256sum {MP}/ROM05').split()[0]
    r2 = dev.must(f'sha256sum {MP}/IMG05').split()[0]
    if (r1, r2) != (want_rom, want_img):
        raise SystemExit('ABORT: read-back mismatch')
    print('  renamed, synced, read-back OK', flush=True)

    print('\n=== stage 4: final verification ===', flush=True)
    post = inventory(dev)
    ok = True
    for n in NAMES:
        want = (want_rom, want_img)[n.startswith('IMG')] if n.endswith('05') else pre[n]
        good = post[n] == want
        ok &= good
        print(f'  {n}: {"OK" if good else "MISMATCH"} {post[n]}')
    same_m = post['markers'] == pre['markers']
    same_p = post['lcdporch'] == pre['lcdporch']
    ok &= same_m and same_p
    print(f'  markers {"unchanged" if same_m else "CHANGED"} {post["markers"]!r}')
    print(f'  .lcdporch {"unchanged" if same_p else "CHANGED"}')
    print('  df after:', post['df'])
    print('  du after:', post['du'], 'KiB')
    dev.must(f'sync; umount {MP}')
    print('  nand mounts now:', dev.must("grep -cE '^/dev/nand[a-h] ' /proc/mounts || true"), flush=True)
    (bdir / 'post-write-state.json').write_text(json.dumps(
        {'state': post, 'verify_ok': bool(ok), 'rom05_sha': want_rom,
         'img05_sha': want_img}, indent=2, ensure_ascii=False), encoding='utf-8')
    print('\nRESULT:', 'ALL CHECKS PASSED' if ok else 'FAILED', flush=True)
    print('Device NOT rebooted.', flush=True)
    dev.close()
    if not ok:
        raise SystemExit(1)


if __name__ == '__main__':
    main()