# -*- coding: utf-8 -*-
"""Light writer: replace group-5 ROM05/IMG05 with prepared/test-grid, keep the old pair as backup.

Only ROM05 + IMG05 (3.4 MB) are backed up instead of the whole 19 MB partition,
because the long RNDIS pull has been dropping the link.

Usage: python tools/write_test_grid_light.py [--write]
"""
import hashlib
import json
import pathlib
import sys
import time

import write_sms_test as W

ROOT = W.ROOT
MP = W.MP
SLOT = W.SLOT
BS = W.BS
SRC = ROOT / 'prepared' / 'test-grid'
NAMES = W.NAMES


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main():
    write_mode = '--write' in sys.argv
    d = W.Dev()

    print('\n=== mount read-only ===', flush=True)
    d.must(f'mkdir -p {MP}')
    d.must(f'mount -t ext4 -o ro,noload /dev/nandh {MP}')
    pre = W.inventory(d)
    print('markers:', repr(pre['markers']))
    print('df:', pre['df'])
    for n in NAMES:
        print(f'  {n}: {pre[n]}')

    print('\n=== backup current ROM05 / IMG05 ===', flush=True)
    stamp = time.strftime('%Y%m%d-%H%M%S')
    bdir = ROOT / 'backups' / f'test-grid-pre-{stamp}'
    bdir.mkdir(parents=True, exist_ok=False)
    old_rom = d.pull_stream(f'dd if={MP}/ROM05 bs=65536 2>/dev/null')
    old_img = d.pull_stream(f'dd if={MP}/IMG05 bs=65536 2>/dev/null')
    (bdir / 'ROM05').write_bytes(old_rom)
    (bdir / 'IMG05').write_bytes(old_img)
    print(f'  ROM05 {len(old_rom)} B sha {sha(old_rom)}', flush=True)
    print(f'  IMG05 {len(old_img)} B sha {sha(old_img)}', flush=True)
    (bdir / 'manifest.json').write_text(json.dumps(
        {'created': stamp, 'purpose': 'group5 ROM05/IMG05 before test-grid write',
         'pre_state': pre, 'rom05_sha': sha(old_rom), 'img05_sha': sha(old_img),
         'restore': 'mount -t ext4 /dev/nandh mnt; cp ROM05/IMG05 back; sync'}, indent=2), encoding='utf-8')
    d.must(f'sync; umount {MP}')
    d.close()

    if not write_mode:
        print('\nCHECK ONLY, no writes.', flush=True)
        return

    d = W.Dev()
    print('\n=== mount rw and write ===', flush=True)
    d.must(f'mount -t ext4 /dev/nandh {MP}')
    re = W.inventory(d)
    for n in NAMES:
        if re[n] != pre[n]:
            raise SystemExit(f'ABORT: {n} changed after rw mount')
    print('baseline re-verified: OK', flush=True)

    raw, chunks = W.slot_chunks(SRC / 'ROM05')
    want_rom = sha(raw)
    want_img = sha((SRC / 'IMG05').read_bytes())

    tmp = f'{MP}/.ROM05.tmp'
    d.must(f': > {tmp}; dd if=/dev/zero of={tmp} bs={BS} count=0 seek={SLOT*6//BS}')
    for seek_blocks, chunk, n in chunks:
        d.push(tmp, chunk, bs=BS, seek_blocks=seek_blocks)
    h = d.must(f'sha256sum {tmp}').split()[0]
    if h != want_rom:
        raise SystemExit(f'ABORT: temp ROM05 {h} != {want_rom}')
    print(f'  ROM05 temp OK {h[:16]}', flush=True)

    tmpi = f'{MP}/.IMG05.tmp'
    d.must(f': > {tmpi}')
    d.push(tmpi, (SRC / 'IMG05').read_bytes(), bs=BS)
    h2 = d.must(f'sha256sum {tmpi}').split()[0]
    if h2 != want_img:
        raise SystemExit(f'ABORT: temp IMG05 {h2} != {want_img}')
    print(f'  IMG05 temp OK {h2[:16]}', flush=True)

    d.must(f'mv {tmp} {MP}/ROM05 && mv {tmpi} {MP}/IMG05 && sync; sleep 1')
    r1 = d.must(f'sha256sum {MP}/ROM05').split()[0]
    r2 = d.must(f'sha256sum {MP}/IMG05').split()[0]
    if (r1, r2) != (want_rom, want_img):
        raise SystemExit('ABORT: read-back mismatch')
    print('  read-back OK', flush=True)

    print('\n=== final check ===', flush=True)
    post = W.inventory(d)
    ok = True
    for n in NAMES:
        want = (want_rom, want_img)[n.startswith('IMG')] if n.endswith('05') else pre[n]
        good = post[n] == want
        ok &= good
        print(f'  {n}: {"OK" if good else "MISMATCH"}')
    print(f'  markers {"unchanged" if post["markers"] == pre["markers"] else "CHANGED"}')
    d.must(f'sync; umount {MP}')
    d.close()
    print('\nRESULT:', 'ALL CHECKS PASSED' if ok else 'FAILED', flush=True)
    if not ok:
        raise SystemExit(1)


if __name__ == '__main__':
    main()