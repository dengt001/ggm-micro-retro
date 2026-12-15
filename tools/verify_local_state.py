"""Read-only integrity check of local artifacts (banks, extra banks, backups)."""
import hashlib, io, json, pathlib, sys
import zstandard as zstd
from PIL import Image

ROOT = pathlib.Path(r'C:\Users\dengt\Documents\ChatGPT\gamegaer micro 刷机')
SLOT = 524288
IMGLIM = [45535, 6220, 149556, 33966]
ok = True

def h(b):
    return hashlib.sha256(b).hexdigest()

def slots(blob):
    for i in range(6):
        yield i, blob[i*SLOT:(i+1)*SLOT]

def decompress_slot(chunk):
    d = zstd.ZstdDecompressor().decompressobj()
    out = d.decompress(chunk)
    return out

def check_bank(rom_path, img_path, manifest, group):
    global ok
    blob = rom_path.read_bytes()
    print(f'[{rom_path.name}] size={len(blob)} expect 3145728 ->', 'OK' if len(blob) == 6*SLOT else 'FAIL')
    if len(blob) != 6*SLOT: ok = False
    for i, chunk in slots(blob):
        used = len(chunk.rstrip(b'\x00'))
        if used == 0:
            print(f'  slot{i+1}: empty')
            continue
        data = decompress_slot(chunk)
        hh = h(data)
        entry = [m for m in manifest if m['group'] == group and m['slot'] == i+1]
        if entry:
            e = entry[0]
            good = (len(data) == e['size'] and hh == e['sha256'])
            print(f'  slot{i+1}: {e["name"]:<16} comp={used:>7} decomp={len(data):>7} sha256={"OK" if good else "FAIL"}')
            if not good: ok = False
        else:
            print(f'  slot{i+1}: comp={used} decomp={len(data)} sha256={hh[:16]} (no manifest entry)')
    if img_path:
        im = img_path.read_bytes()
        print(f'[{img_path.name}] size={len(im)} expect 235277 ->', 'OK' if len(im) == sum(IMGLIM) else 'FAIL')
        if len(im) != sum(IMGLIM): ok = False
        off = 0
        for n, lim in enumerate(IMGLIM, 1):
            seg = im[off:off+lim]; off += lim
            real = len(seg.rstrip(b'\x00'))
            try:
                image = Image.open(io.BytesIO(seg[:real]))
                image.load()
                print(f'  png{n}: {real}/{lim} bytes, {image.size} {image.mode} decode OK')
            except Exception as ex:
                print(f'  png{n}: FAIL {real}/{lim} {ex}')
                ok = False

print('=== group1 (prepared/banks) ===')
m1 = json.loads((ROOT/'prepared/banks/manifest.json').read_text(encoding='utf-8'))
check_bank(ROOT/'prepared/banks/ROM01', ROOT/'prepared/banks/IMG01', m1, 1)

print('\n=== group2/3 (prepared/extra-banks) ===')
m23 = json.loads((ROOT/'prepared/extra-banks/manifest.json').read_text(encoding='utf-8'))
for g in (2, 3):
    check_bank(ROOT/f'prepared/extra-banks/ROM0{g}', ROOT/f'prepared/extra-banks/IMG0{g}', m23, g)

print('\n=== backups/one-group-20261117-142429 ===')
bdir = ROOT/'backups/one-group-20261117-142429'
man = json.loads((bdir/'manifest.json').read_text(encoding='utf-8'))
print('manifest:', json.dumps(man, ensure_ascii=False)[:400])
for name, meta in man.items():
    p = bdir/(name if name.endswith('.img') else name+'.img')
    if not p.exists():
        print(f'  {name}: file missing (manifest key)')
        continue
    data = p.read_bytes()
    good = len(data) == meta['bytes'] and h(data) == meta['sha256']
    print(f'  {p.name}: {len(data)} vs {meta["bytes"]} sha256={"OK" if good else "FAIL"}')
    if not good: ok = False

print('\n=== backups/current-20261117 (pre-flash) ===')
cdir = ROOT/'backups/current-20261117'
sha = json.loads((cdir/'SHA256.json').read_text(encoding='utf-8'))
for entry in sha:
    p = pathlib.Path(entry['Path'])
    if not p.exists():
        print(f'  {p.name}: MISSING'); ok = False; continue
    good = h(p.read_bytes()).upper() == entry['Hash'].upper()
    print(f'  {p.name}: {p.stat().st_size} bytes sha256 {"OK" if good else "FAIL"}')
    if not good: ok = False

print('\nRESULT:', 'ALL OK' if ok else 'PROBLEMS FOUND')
sys.exit(0 if ok else 1)