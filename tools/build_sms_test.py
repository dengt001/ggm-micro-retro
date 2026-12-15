# -*- coding: utf-8 -*-
"""Build the SMS test bank that temporarily replaces group 5 (ROM05 / IMG05).

Same container format as the GG banks:
  ROM05 = 6 slots x 524288 bytes, each slot = one zstd frame + zero padding
  IMG05 = 4 PNGs padded to [45535, 6220, 149556, 33966]
"""
from pathlib import Path
import hashlib, io, json
import zstandard as zstd
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SMS = ROOT / 'SMS（107个）'
PORT = ROOT / 'SMS移植测试'
COMMON = ROOT / 'tools/Gamp/Set/Common'
OUT = ROOT / 'prepared/sms-test'
SLOT = 524288
LIMITS = [45535, 6220, 149556, 33966]

# (rom path, cover png, menu label)
GAMES = [
    (PORT / 'smb.sms', PORT / 'smb-cover.png', '超级马里奥兄弟'),
    (SMS / 'S 神奇男孩3.sms', SMS / 'S 神奇男孩3.png', '神奇男孩3'),
    (SMS / 'C 超级忍.sms', SMS / 'C 超级忍.png', '超级忍'),
    (SMS / 'Z 战斧.sms', SMS / 'Z 战斧.png', '战斧'),
    (SMS / 'Q 强力战机2.sms', SMS / 'Q 强力战机2.png', '强力战机2'),
    (SMS / 'L 雷霆之刃.sms', SMS / 'L 雷霆之刃.png', '雷霆之刃'),
]


def load(p):
    b = Path(p).read_bytes()
    if b.find(b'TMR SEGA') != 0x7FF0 and b.find(b'TMR SEGA', 512) == 512 + 0x7FF0:
        b = b[512:]                       # drop the 512-byte copier header
    if len(b) > SLOT:
        raise SystemExit(f'{p.name}: {len(b)} > 512KiB')
    hdr = b.find(b'TMR SEGA')
    if hdr < 0:
        raise SystemExit(f'{p.name}: no TMR SEGA header')
    return b, hdr


def main():
    rom = bytearray(SLOT * 6)
    man = []
    for i, (p, _, lab) in enumerate(GAMES):
        data, hdr = load(p)
        comp = zstd.ZstdCompressor(level=9).compress(data)
        if len(comp) > SLOT:
            comp = zstd.ZstdCompressor(level=19).compress(data)
        if len(comp) > SLOT:
            raise SystemExit(f'{p.name}: compressed {len(comp)} > 524288')
        if zstd.ZstdDecompressor().decompress(comp) != data:
            raise SystemExit(f'{p.name}: roundtrip mismatch')
        rom[i * SLOT:i * SLOT + len(comp)] = comp
        man.append({'slot': i + 1, 'file': p.name, 'path': str(p), 'label': lab, 'size': len(data),
                    'sha256': hashlib.sha256(data).hexdigest(), 'compressed': len(comp),
                    'hdr': hdr})
        print(f'  slot{i+1} {lab:<9} raw {len(data):>7} comp {len(comp):>7} '
              f'({len(comp)/SLOT*100:5.1f}%) hdr@{hdr}')

    imgs = [Image.open(COMMON / f'{n:02d}.png').convert('RGB') for n in range(1, 5)]
    tf = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 17)
    tiny = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 12)

    d = ImageDraw.Draw(imgs[0])
    for j, (_, _, lab) in enumerate(GAMES):
        box = d.textbbox((0, 0), lab, font=tf)
        x = (240 - (box[2] - box[0])) // 2
        y = 155 + 28 * j
        d.text((x + 1, y + 1), lab, font=tf, fill='black')
        d.text((x, y), lab, font=tf, fill='white')
    d.text((87, 324), '设置', font=tf, fill='white')

    for j, (_, cov, _) in enumerate(GAMES):
        art = Image.open(cov).convert('RGB')
        imgs[1].paste(art.resize((12, 60)), (1 + 22 * j, 1))
        imgs[3].paste(art.resize((51, 58)), (2 + 59 * j, 2))

    d = ImageDraw.Draw(imgs[2])
    for j, (_, _, lab) in enumerate(GAMES):
        d.text((29, 13 + 15 * j), lab, font=tiny, fill='white')

    full = b''
    segs = []
    for n, (im, lim) in enumerate(zip(imgs, LIMITS), 1):
        st = io.BytesIO()
        im.quantize(colors=128, method=Image.Quantize.MEDIANCUT).save(st, format='PNG', optimize=True)
        b = st.getvalue()
        if len(b) > lim:
            raise SystemExit(f'png{n}: {len(b)} > {lim}')
        segs.append(b)
        full += b + bytes(lim - len(b))

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'ROM05').write_bytes(rom)
    (OUT / 'IMG05').write_bytes(full)
    for n, b in enumerate(segs, 1):
        (OUT / f'sms-{n:02d}.png').write_bytes(b)
    (OUT / 'manifest.json').write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'\nROM05 {len(rom)} B sha {hashlib.sha256(rom).hexdigest()}')
    print(f'IMG05 {len(full)} B sha {hashlib.sha256(full).hexdigest()}')
    print('payload', sum(m['compressed'] for m in man), 'B =',
          round(sum(m['compressed'] for m in man) / 1024), 'KiB')


main()