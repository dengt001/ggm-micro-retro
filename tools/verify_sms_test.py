# -*- coding: utf-8 -*-
"""Verify prepared/sms-test: decompress each slot back and compare with the SMS source."""
from pathlib import Path
import hashlib, io, json
import zstandard as zstd
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SMS = ROOT / 'SMS（107个）'
OUT = ROOT / 'prepared/sms-test'
SLOT = 524288
LIMITS = [45535, 6220, 149556, 33966]

man = json.loads((OUT / 'manifest.json').read_text(encoding='utf-8'))
rom = (OUT / 'ROM05').read_bytes()
img = (OUT / 'IMG05').read_bytes()
assert len(rom) == SLOT * 6 and len(img) == sum(LIMITS)
ok = True
for m in man:
    slot = rom[(m['slot'] - 1) * SLOT:m['slot'] * SLOT]
    dobj = zstd.ZstdDecompressor().decompressobj()
    out = dobj.decompress(slot)
    src = Path(m['path']).read_bytes()
    if src.find(b'TMR SEGA') != 0x7FF0 and src.find(b'TMR SEGA', 512) == 512 + 0x7FF0:
        src = src[512:]
    good = out == src and hashlib.sha256(out).hexdigest() == m['sha256']
    ok &= good
    print(f'slot{m["slot"]} {m["label"]:<10} raw {len(out):>7} hdr@{out.find(b"TMR SEGA")} '
          f'{"OK" if good else "MISMATCH"}')
off = 0
for n, lim in enumerate(LIMITS, 1):
    seg = img[off:off + lim]
    off += lim
    im = Image.open(io.BytesIO(seg)); im.load()
    print(f'png{n}: {len(seg.rstrip(bytes(1)))} used / {lim}, decode {im.size}')
print('\nSMS TEST BANK:', 'ALL OK' if ok else 'PROBLEM')