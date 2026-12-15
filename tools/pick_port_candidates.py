# -*- coding: utf-8 -*-
"""Check SMS candidates: header type, 512-byte copier header, compressed size in a 512KiB slot."""
from pathlib import Path
import hashlib
import zstandard as zstd

ROOT = Path(__file__).resolve().parent.parent
SMS = ROOT / 'SMS（107个）'
FC = ROOT / 'FC-游戏大全（1557个）'
SLOT = 524288

SMS_CAND = ['T 太空战斗机1', 'P 泡泡龙', 'S 所罗门之匙', 'S 神奇男孩1', 'S 兽王记', 'S 送报童',
            'Z 战斧', 'C 冲破火网', 'F 飞龙出击', 'M 魔界村', 'C 吃豆小精灵', 'K 空中魂斗罗',
            'S 索尼克1', 'R 忍者龙剑传', 'L 雷霆之刃', 'Z 战场之狼']

print('=== SMS candidates ===')
for n in SMS_CAND:
    p = SMS / (n + '.sms')
    b = p.read_bytes()
    n0 = len(b)
    note = ''
    if n0 % 512 == 512 % 512 and n0 > SLOT:
        note = 'over slot'
    hdr = b.find(b'TMR SEGA')
    stripped = None
    if n0 == SLOT + 512 or (n0 > SLOT and n0 - 512 <= SLOT):
        # candidate 512-byte copier header
        if b[512:512 + 32752 + 8].find(b'TMR SEGA') >= 0 and hdr != 32752:
            stripped = b[512:]
            note = f'strip 512B copier header -> {len(stripped)}'
    data = stripped if stripped is not None else b
    fit = len(data) <= SLOT
    comp = len(zstd.ZstdCompressor(level=9).compress(data)) if fit else -1
    print(f'{n:16s} raw {n0:>7} hdr@{hdr if hdr>=0 else "-":>6} fit {"Y" if fit else "N"} '
          f'comp {comp if comp>=0 else "-":>7} ({comp/SLOT*100:5.1f}%) {note}')

print('\n=== FC sample: mapper / size distribution ===')
from collections import Counter
cnt = Counter()
sizes = Counter()
for f in sorted(FC.glob('*.nes')):
    b = f.read_bytes()[:16]
    if b[:4] == b'NES\x1a':
        m = (b[6] >> 4) | (b[7] & 0xF0)
        cnt[m] += 1
        sizes[len(f.read_bytes())] += 1
    else:
        cnt['no-inES'] += 1
print('mappers:', cnt.most_common(12))
print('file sizes:', sizes.most_common(8))