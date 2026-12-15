# -*- coding: utf-8 -*-
"""Write groups 4 and 5 to the Game Gear Micro, keeping groups 1-3 untouched.

Design notes
------------
* Only /dev/nandh (UDISK, holds ROM0x / IMG0x / markers) is mounted, and only
  during the write stage.  /dev/nande and /dev/nandd are never mounted rw and
  never written.
* ROM files are 6 x 524288 byte slots: one zstd stream + zero padding per slot.
  The vendor ships the empty slots as *sparse* all-zero files, so we build the
  new ROM sparsely too (truncate to 3 MiB, then dd only the compressed bytes at
  each slot offset).  The read-back is a full-file sha256, so a sparse write is
  proven byte-identical to the local file.
* temp file -> hash compare -> atomic rename -> sync -> read back.
* Any mismatch aborts.  Rollback restores the vendor placeholder: ROM = sparse
  3 MiB of zeros, IMG = the downloaded backup copy.

Usage:
  python tools/write_new_groups.py --check     # read-only, no writes at all
  python tools/write_new_groups.py --write     # backup + write + verify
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
GROUPS = [4, 5]
LOCAL = ROOT / 'prepared' / 'new-banks'
BASE_LOCAL = {  # device name -> local reference file
    'ROM01': ROOT / 'prepared' / 'banks' / 'ROM01',
    'IMG01': ROOT / 'prepared' / 'banks' / 'IMG01',
    'ROM02': ROOT / 'prepared' / 'extra-banks' / 'ROM02',
    'IMG02': ROOT / 'prepared' / 'extra-banks' / 'IMG02',
    'ROM03': ROOT / 'prepared' / 'extra-banks' / 'ROM03',
    'IMG03': ROOT / 'prepared' / 'extra-banks' / 'IMG03',
}
ZERO_ROM = hashlib.sha256(bytes(SLOT * 6)).hexdigest()

PS = ("$a=Get-NetAdapter | Where-Object {$_.InterfaceDescription -match "
      "'Remote NDIS based Internet Sharing Device' -and $_.Status -eq 'Up'}; "
      "if (@($a).Count -ne 1) { exit 1 }; "
      "(Get-NetIPAddress -InterfaceIndex $a.ifIndex -AddressFamily IPv4 | "
      "Where-Object IPAddress -like '169.254.*' | Select-Object -First 1 -ExpandProperty IPAddress)")


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha_file(p):
    return sha_bytes(pathlib.Path(p).read_bytes())


class Dev:
    def __init__(self):
        local_ip = subprocess.check_output(
            ['powershell', '-NoProfile', '-Command', PS], text=True).strip()
        s = socket.socket(); s.bind((local_ip, 0)); s.settimeout(30)
        s.connect((DEVICE_IP, 22))
        self.t = paramiko.Transport(s); self.t.start_client(timeout=25)
        self.t.auth_none('root')
        print(f'[conn] local {local_ip} -> {DEVICE_IP}')

    def run(self, cmd, timeout=300):
        c = self.t.open_session(); c.settimeout(timeout); c.exec_command(cmd)
        out = c.makefile('rb').read(); c.makefile_stderr('rb').read()
        rc = c.recv_exit_status()
        return rc, out.decode(errors='replace').strip()

    def must(self, cmd, timeout=300):
        rc, out = self.run(cmd, timeout)
        if rc != 0:
            raise SystemExit(f'ABORT: command failed rc={rc}: {cmd}\n{out}')
        return out

    def push(self, target, data, bs=BS, seek_blocks=0, timeout=600):
        """Stream `data` into `target` via busybox dd."""
        conv = ' conv=notrunc' if seek_blocks or True else ''
        cmd = f'dd of={target} bs={bs} seek={seek_blocks}{conv} 2>/dev/null'
        c = self.t.open_session(); c.settimeout(timeout)
        c.exec_command(cmd)
        stdin = c.makefile('wb')
        stdin.write(data); stdin.flush(); stdin.close()
        c.shutdown_write()          # busybox dd waits for EOF, not just the channel file close
        rc = c.recv_exit_status()
        c.makefile('rb').read(); c.makefile_stderr('rb').read()
        if rc != 0:
            raise SystemExit(f'ABORT: dd into {target} failed rc={rc}')

    def pull(self, src, timeout=300):
        c = self.t.open_session(); c.settimeout(timeout); c.exec_command(f'cat {src}')
        data = c.makefile('rb').read(); c.recv_exit_status()
        c.makefile_stderr('rb').read()
        return data

    def close(self):
        self.t.close()


def slot_stream_len(slot_bytes):
    """Exact byte length of the zstd stream at the head of a slot."""
    dobj = zstandard.ZstdDecompressor().decompressobj()
    out = dobj.decompress(slot_bytes)
    consumed = len(slot_bytes) - len(dobj.unused_data)
    return consumed, out


def plan_rom(path):
    raw = pathlib.Path(path).read_bytes()
    assert len(raw) == SLOT * 6, f'{path}: size {len(raw)}'
    chunks = []
    for i in range(6):
        slot = raw[i * SLOT:(i + 1) * SLOT]
        n, out = slot_stream_len(slot)
        tail = slot[n:]
        assert set(tail) <= {0}, f'{path} slot {i+1}: padding is not zero'
        if n == 0:
            continue
        padded = slot[:n] + bytes((-n) % BS)
        chunks.append((i * SLOT // BS, padded, n))
    return raw, chunks


def device_state(dev):
    """Read-only inventory of nandh while it is mounted at MP."""
    st = {}
    st['markers'] = dev.must(f'ls -a {MP} | grep -E "^\\.[1-7]$" | sort | tr "\\n" " "') or ''
    st['lcdporch'] = dev.must(f'sha256sum {MP}/.lcdporch').split()[0]
    for name in ['ROM01', 'IMG01', 'ROM02', 'IMG02', 'ROM03', 'IMG03',
                 'ROM04', 'IMG04', 'ROM05', 'IMG05', 'ROM06', 'IMG06']:
        rc, out = dev.run(f'[ -e {MP}/{name} ] && sha256sum {MP}/{name}')
        st[name] = out.split()[0] if out else 'MISSING'
    st['df'] = dev.must(f'df -k {MP} | tail -1')
    st['du'] = dev.must(f'du -sk {MP}')
    return st


def main():
    write_mode = '--write' in sys.argv
    dev = Dev()

    # ---------- stage 0: environment sanity ----------
    print('\n=== stage 0: environment ===')
    mounts = dev.must('cat /proc/mounts')
    for line in mounts.splitlines():
        if line.startswith('/dev/nand'):
            if 'ggm-h' in line:
                print(f'cleaning up leftover mount of ours: {line}')
                dev.must(f'sync; umount {MP}')
            else:
                raise SystemExit(f'ABORT: nand mounted somewhere unexpected: {line}')
    print('nand partitions not mounted in this RAM recovery system: OK')

    # ---------- stage 1: read-only inventory ----------
    print('\n=== stage 1: read-only inventory ===')
    dev.must(f'mkdir -p {MP} && mount -t ext4 -o ro,noload /dev/nandh {MP}')
    st = device_state(dev)
    print('markers         :', repr(st['markers']))
    print('.lcdporch       :', st['lcdporch'])
    print('df              :', st['df'])
    print('du              :', st['du'])
    for name, ref in BASE_LOCAL.items():
        local = sha_file(ref)
        print(f'{name:6s} device {st[name][:20]} local {local[:20]} '
              f'{"MATCH" if st[name] == local else "MISMATCH"}')
        if st[name] != local:
            raise SystemExit(f'ABORT: {name} does not match the verified local baseline')
    for g in GROUPS:
        if st[f'ROM{g:02d}'] != ZERO_ROM:
            raise SystemExit(f'ABORT: ROM{g:02d} is not the all-zero placeholder: {st[f"ROM{g:02d}"]}')
        print(f'ROM{g:02d} is the all-zero (sparse) placeholder: OK')
    for n in ['ROM06', 'IMG06']:
        print(f'{n} left untouched, hash {st[n][:20]}')
    dev.must(f'sync; umount {MP}')

    if not write_mode:
        print('\nCHECK ONLY. No writes performed. Re-run with --write to install groups 4/5.')
        dev.close(); return

    # ---------- stage 2: pre-write backup ----------
    print('\n=== stage 2: pre-write backup ===')
    stamp = time.strftime('%Y%m%d-%H%M%S')
    bdir = ROOT / 'backups' / f'pre-write-{stamp}'
    if bdir.exists():
        bdir = ROOT / 'backups' / f'pre-write-{stamp}-2'
    bdir.mkdir(parents=True, exist_ok=False)
    dev.must(f'mount -t ext4 -o ro,noload /dev/nandh {MP}')
    backup = {}
    for g in GROUPS:
        img = dev.pull(f'{MP}/IMG{g:02d}')
        assert len(img) == 235277, f'IMG{g:02d} unexpected size {len(img)}'
        (bdir / f'IMG{g:02d}.orig').write_bytes(img)
        backup[f'IMG{g:02d}'] = {'size': len(img), 'sha256': sha_bytes(img),
                                 'file': f'IMG{g:02d}.orig'}
        backup[f'ROM{g:02d}'] = {'size': SLOT * 6, 'sha256': ZERO_ROM,
                                 'file': None,
                                 'restore': 'sparse 3MiB of zeros (vendor placeholder)'}
    dev.must(f'sync; umount {MP}')
    manifest = {'created': stamp, 'device_ip': DEVICE_IP, 'pre_write_state': st,
                'restore_of_targets': backup}
    (bdir / 'manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False),
                                       encoding='utf-8')
    print(f'backup written to {bdir}')
    for k, v in backup.items():
        print(f'  {k}: {v["sha256"][:20]} ({v["size"]} B)')

    # ---------- stage 3: write ----------
    print('\n=== stage 3: write groups 4/5 ===')
    dev.must(f'mount -t ext4 /dev/nandh {MP}')
    # journal replay happens on the first rw mount; re-verify the baseline before writing
    recheck = device_state(dev)
    print('after rw mount:', recheck['df'])
    for name, ref in BASE_LOCAL.items():
        if recheck[name] != sha_file(ref):
            raise SystemExit(f'ABORT: {name} changed after rw mount: {recheck[name]}')
        if recheck[name] != st[name]:
            raise SystemExit(f'ABORT: {name} differs from the read-only inventory')
    if recheck['markers'] != st['markers'] or recheck['lcdporch'] != st['lcdporch']:
        raise SystemExit('ABORT: markers / .lcdporch changed after rw mount')
    print('baseline re-verified after rw mount: OK')
    local_hashes = {}
    for g in GROUPS:
        rom = LOCAL / f'ROM{g:02d}'
        img = LOCAL / f'IMG{g:02d}'
        raw, chunks = plan_rom(rom)
        need_kb = sum(len(c[1]) for c in chunks) // 1024 + 240
        free_kb = int(dev.must(f'df -k {MP} | tail -1 | tr -s " " | cut -d" " -f4'))
        print(f'group {g}: sparse payload {need_kb} KiB, free before {free_kb} KiB')
        if free_kb < need_kb + 1024:
            raise SystemExit(f'ABORT: not enough free space for group {g}')

        tmp_rom = f'{MP}/.ROM{g:02d}.tmp'
        dev.must(f': > {tmp_rom}; dd if=/dev/zero of={tmp_rom} bs={BS} count=0 seek={SLOT*6//BS}')
        for seek_blocks, chunk, n in chunks:
            print(f'    slot @{seek_blocks*BS} stream {n} B', flush=True)
            dev.push(tmp_rom, chunk, bs=BS, seek_blocks=seek_blocks)
        h = dev.must(f'sha256sum {tmp_rom}').split()[0]
        if h != sha_bytes(raw):
            raise SystemExit(f'ABORT: temp ROM{g:02d} hash mismatch {h}')
        print(f'  ROM{g:02d} temp verified {h[:20]}')

        tmp_img = f'{MP}/.IMG{g:02d}.tmp'
        dev.must(f': > {tmp_img}')
        dev.push(tmp_img, img.read_bytes(), bs=BS)
        h2 = dev.must(f'sha256sum {tmp_img}').split()[0]
        if h2 != sha_file(img):
            raise SystemExit(f'ABORT: temp IMG{g:02d} hash mismatch {h2}')
        print(f'  IMG{g:02d} temp verified {h2[:20]}')

        dev.must(f'mv {tmp_rom} {MP}/ROM{g:02d} && mv {tmp_img} {MP}/IMG{g:02d}')
        tiny = 1
        dev.must(f'sync; sleep {tiny}')
        h3 = dev.must(f'sha256sum {MP}/ROM{g:02d}').split()[0]
        h4 = dev.must(f'sha256sum {MP}/IMG{g:02d}').split()[0]
        if (h3, h4) != (sha_bytes(raw), sha_file(img)):
            raise SystemExit(f'ABORT: read-back mismatch for group {g}: {h3} {h4}')
        print(f'  group {g} renamed + synced, read-back OK')
        local_hashes[f'ROM{g:02d}'] = (sha_bytes(raw), len(raw))
        local_hashes[f'IMG{g:02d}'] = (sha_file(img), len(img.read_bytes()))

    # ---------- stage 4: final verification ----------
    print('\n=== stage 4: final verification ===')
    post = device_state(dev)
    ok = True
    for name, ref in BASE_LOCAL.items():
        good = post[name] == sha_file(ref)
        ok &= good
        print(f'{name}: {"unchanged" if good else "CHANGED !!"} {post[name][:20]}')
    for g in GROUPS:
        for name in [f'ROM{g:02d}', f'IMG{g:02d}']:
            want = local_hashes[name][0]
            good = post[name] == want
            ok &= good
            print(f'{name}: {"new file OK" if good else "MISMATCH !!"} {post[name][:20]}')
    for name in ['ROM06', 'IMG06']:
        good = post[name] == st[name]
        ok &= good
        print(f'{name}: {"untouched" if good else "CHANGED !!"} {post[name][:20]}')
    same_markers = post['markers'] == st['markers']
    ok &= same_markers
    print(f'markers: {"unchanged" if same_markers else "CHANGED !!"} {post["markers"]!r}')
    same_porch = post['lcdporch'] == st['lcdporch']
    ok &= same_porch
    print(f'.lcdporch: {"unchanged" if same_porch else "CHANGED !!"}')
    print('df after:', post['df'])
    print('du after:', post['du'])

    dev.must(f'sync; umount {MP}')
    print('unmounted, nand partitions back to unmounted state:',
          dev.must("grep -cE '^/dev/nand[a-h] ' /proc/mounts || true"))
    with open(bdir / 'post-write-state.json', 'w', encoding='utf-8') as f:
        json.dump({'state': post, 'verify_ok': bool(ok)}, f, indent=2, ensure_ascii=False)
    print('\nRESULT:', 'ALL CHECKS PASSED' if ok else 'FAILED - see above')
    if not ok:
        raise SystemExit(1)
    print('Device NOT rebooted. Do a cold boot yourself to test group 4/5.')
    dev.close()


if __name__ == '__main__':
    main()