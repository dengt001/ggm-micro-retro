# -*- coding: utf-8 -*-
"""Independent verification of prepared/replan ROMxx / IMGxx."""
from pathlib import Path
import hashlib, io, json
import zstandard as zstd
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'GG（103个）'
OUT = ROOT / 'prepared/replan'
SLOT = 524288
LIMITS = [45535, 6220, 149556, 33966]

man = json.loads((OUT / 'manifest.json').read_text(encoding='utf-8'))
by_group = {}
for m in man:
    by_group.setdefault(m['group'], []).append(m)

ok = True
for g in sorted(by_group):
    rom = (OUT / f'ROM{g:02d}').read_bytes()
    img = (OUT / f'IMG{g:02d}').read_bytes()
    assert len(rom) == SLOT * 6, f'ROM{g:02d} size {len(rom)}'
    assert len(img) == sum(LIMITS), f'IMG{g:02d} size {len(img)}'
    print(f'--- group {g}  ROM {len(rom)} B  IMG {len(img)} B ---')
    for m in sorted(by_group[g], key=lambda x: x['slot']):
        slot = rom[(m['slot'] - 1) * SLOT:m['slot'] * SLOT]
        dobj = zstd.ZstdDecompressor().decompressobj()
        out = dobj.decompress(slot)
        src = (SRC / (m['name'] + '.gg')).read_bytes()
        h_src = hashlib.sha256(src).hexdigest()
        h_out = hashlib.sha256(out).hexdigest()
        good = (out == src) and h_out == m['sha256'] == h_src
        ok &= good
        print(f'  slot{m["slot"]} {m["label"]:<14} comp {m["compressed"]:>7} '
              f'raw {len(out):>7} {"OK" if good else "MISMATCH"}')
    off = 0
    for n, lim in enumerate(LIMITS, 1):
        seg = img[off:off + lim]
        off += lim
        im = Image.open(io.BytesIO(seg))
        im.load()
        print(f'  png{n}: {len(seg.rstrip(chr(0).encode())):>6} used / {lim:>6} limit, decode {im.size} OK')

print('\nLOCAL BUILD:', 'ALL OK' if ok else 'PROBLEM')