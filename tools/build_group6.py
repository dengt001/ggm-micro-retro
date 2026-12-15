# -*- coding: utf-8 -*-
"""Build bank files ROM06/IMG06 (group 6) -- non-action lineup.

Same format as build_new_banks.py:
  ROMxx = 6 slots x 524288 bytes, each slot = one zstd frame + zero padding
  IMGxx = 4 PNGs padded to [45535, 6220, 149556, 33966] = 235277 bytes
"""
from pathlib import Path
import hashlib, io, json
import zstandard as zstd
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'GG（103个）'
COMMON = ROOT / 'tools/Gamp/Set/Common'
OUT = ROOT / 'prepared/group6'
SLOT = 524288
LIMITS = [45535, 6220, 149556, 33966]

LABEL = {'S 索尼克3': '索尼克混沌', 'Z 真宝珠小子': '祖尔魔灵'}

GROUPS = {
    1: ['S 索尼克1', 'S 索尼克3', 'C 超级忍1', 'C 超级忍2', 'T 塔尔斯大冒险', 'Z 真宝珠小子'],
    2: ['N 怒之铁拳2', 'A 阿拉丁', 'S 狮子王', 'T 唐老鸭2', 'X 吸血鬼复苏', 'R 忍者龙剑传'],
    3: ['S 索尼克赛车2', 'C 吃豆小精灵', 'K 口袋台球', 'C 仓库番', 'S 侍魂', 'E 饿狼传说特别版'],
    4: ['L 洛克人', 'S 双截龙', 'R 忍者蛙', 'Q 蚯蚓战士', 'C 超级战斗坦克', 'Z 真人快打3'],
    5: ['S 索尼克2', 'B 蝙蝠侠2', 'Z 侏罗纪公园', 'T 铁血战士2', 'X战警2', 'M 美国队长与复仇者'],
    6: ['S 索尼克赛车1', 'W 网球', 'G 灌篮高手', 'S 索尼克弹珠台', 'S 索尼克迷宫', 'T 太空哈利'],
}
GROUP = 6


def label(name):
    if name in LABEL:
        return LABEL[name]
    parts = name.split(' ', 1)
    return parts[1] if len(parts) == 2 else name


def build():
    games = GROUPS[GROUP]
    rom = bytearray(SLOT * 6)
    manifest = []
    for j, title in enumerate(games):
        data = (SRC / (title + '.gg')).read_bytes()
        if len(data) > SLOT:
            raise SystemExit(f'{title}: ROM {len(data)} > 512KiB slot')
        head = data[:16]
        if head[:8] != b'TMR SEGA':
            print(f'  WARN header {title}: {head.hex()}')
        comp = zstd.ZstdCompressor(level=9).compress(data)
        if len(comp) > SLOT:
            comp = zstd.ZstdCompressor(level=19).compress(data)
        if len(comp) > SLOT:
            raise SystemExit(f'{title}: compressed {len(comp)} > 524288')
        if zstd.ZstdDecompressor().decompressobj().decompress(comp) != data:
            raise SystemExit(f'{title}: roundtrip mismatch')
        rom[j * SLOT:j * SLOT + len(comp)] = comp
        manifest.append({'group': GROUP, 'slot': j + 1, 'name': title, 'label': label(title),
                         'size': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
                         'compressed': len(comp)})
        print(f'  slot{j+1} {label(title):<12} rom={len(data):>7} comp={len(comp):>7} '
              f'({len(comp)/SLOT*100:5.1f}% of slot)')

    imgs = [Image.open(COMMON / f'{n:02}.png').convert('RGB') for n in range(1, 5)]
    title_font = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 17)
    tiny = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 12)

    d = ImageDraw.Draw(imgs[0])
    for j, t in enumerate(games):
        txt = label(t)
        box = d.textbbox((0, 0), txt, font=title_font)
        x = (240 - (box[2] - box[0])) // 2
        y = 155 + 28 * j
        d.text((x + 1, y + 1), txt, font=title_font, fill='black')
        d.text((x, y), txt, font=title_font, fill='white')
    d.text((87, 324), '设置', font=title_font, fill='white')

    for j, t in enumerate(games):
        art = Image.open(SRC / (t + '.png')).convert('RGB')
        imgs[1].paste(art.resize((12, 60)), (1 + 22 * j, 1))
        imgs[3].paste(art.resize((51, 58)), (2 + 59 * j, 2))

    d = ImageDraw.Draw(imgs[2])
    for col in range(6):
        for bank in sorted(GROUPS):
            name = GROUPS[bank][col] if col < len(GROUPS[bank]) else None
            if not name:
                continue
            d.text((29 + col * 240, 15 + 16 * (bank - 1)),
                   label(name), font=tiny,
                   fill='white' if bank == GROUP else '#b4b4b4')

    full = b''
    segs = []
    for n, (im, lim) in enumerate(zip(imgs, LIMITS), 1):
        stream = io.BytesIO()
        im.quantize(colors=128, method=Image.Quantize.MEDIANCUT).save(stream, format='PNG', optimize=True)
        b = stream.getvalue()
        if len(b) > lim:
            raise SystemExit(f'png{n}: {len(b)} > {lim}')
        print(f'  png{n}: {len(b):>6} / {lim}')
        segs.append(b)
        full += b + bytes(lim - len(b))

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'ROM06').write_bytes(rom)
    (OUT / 'IMG06').write_bytes(full)
    for n, b in enumerate(segs, 1):
        (OUT / f'group6-{n:02}.png').write_bytes(b)
    (OUT / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'\nROM06 {len(rom)} B sha {hashlib.sha256(rom).hexdigest()}')
    print(f'IMG06 {len(full)} B sha {hashlib.sha256(full).hexdigest()}')
    print('payload allocated:', sum((m["compressed"] + (-m["compressed"]) % 4096) for m in manifest))
    return manifest


build()