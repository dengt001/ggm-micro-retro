# -*- coding: utf-8 -*-
"""Independent read-back check of prepared/new-banks ROM04/ROM05/IMG04/IMG05."""
from pathlib import Path
import hashlib, io, json
import zstandard as zstd
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / 'prepared/new-banks'
SLOT, LIMITS = 524288, [45535, 6220, 149556, 33966]
man = json.loads((D / 'manifest.json').read_text(encoding='utf-8'))
ok = True

for g in (4, 5):
    blob = (D / f'ROM0{g}').read_bytes()
    good = len(blob) == SLOT * 6
    print(f'ROM0{g}: {len(blob)} bytes (expect 3145728) ->', 'OK' if good else 'FAIL')
    ok &= good
    for i in range(6):
        chunk = blob[i*SLOT:(i+1)*SLOT]
        data = zstd.ZstdDecompressor().decompressobj().decompress(chunk)
        e = [m for m in man if m['group'] == g and m['slot'] == i+1][0]
        src = (ROOT / 'GG（103个）' / (e['name'] + '.gg')).read_bytes()
        cond = data == src and hashlib.sha256(data).hexdigest() == e['sha256']
        print(f'  slot{i+1}: payload={len(chunk.rstrip(bytes(1))):>7} bytes, decompressed={len(data):>7}, '
              f'matches source ->', 'OK' if cond else 'FAIL')
        ok &= cond
    img = (D / f'IMG0{g}').read_bytes()
    good = len(img) == sum(LIMITS)
    print(f'IMG0{g}: {len(img)} bytes ->', 'OK' if good else 'FAIL')
    ok &= good
    off = 0
    for n, lim in enumerate(LIMITS, 1):
        seg = img[off:off+lim]; off += lim
        real = len(seg.rstrip(bytes(1)))
        try:
            im = Image.open(io.BytesIO(seg[:real])); im.load()
            print(f'  png{n}: {real}/{lim}, {im.size} {im.mode} -> OK')
        except Exception as ex:
            print(f'  png{n}: FAIL {ex}'); ok = False

print('RESULT:', 'ALL OK' if ok else 'FAILED')