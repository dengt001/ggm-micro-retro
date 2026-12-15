# -*- coding: utf-8 -*-
"""Survey compressed size of every GG rom at zstd level 9 (fallback 19)."""
import hashlib
from pathlib import Path
import zstandard as zstd

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'GG（103个）'
SLOT = 524288
USED = set()
for g in ['1', '2', '3', '4', '5']:
    pass
USED = {
    'S 索尼克1', 'S 索尼克3', 'C 超级忍1', 'C 超级忍2', 'T 塔尔斯大冒险', 'Z 真宝珠小子',
    'N 怒之铁拳2', 'A 阿拉丁', 'S 狮子王', 'T 唐老鸭2', 'X 吸血鬼复苏', 'R 忍者龙剑传',
    'S 索尼克赛车2', 'C 吃豆小精灵', 'K 口袋台球', 'C 仓库番', 'S 侍魂', 'E 饿狼传说特别版',
    'L 洛克人', 'S 双截龙', 'R 忍者蛙', 'Q 蚯蚓战士', 'C 超级战斗坦克', 'Z 真人快打3',
    'S 索尼克2', 'B 蝙蝠侠2', 'Z 侏罗纪公园', 'T 铁血战士2', 'X战警2', 'M 美国队长与复仇者',
}
rows = []
for f in sorted(SRC.glob('*.gg')):
    data = f.read_bytes()
    if len(data) > SLOT:
        rows.append((f.stem, len(data), -1, -1))
        continue
    c9 = len(zstd.ZstdCompressor(level=9).compress(data))
    rows.append((f.stem, len(data), c9, c9))

print(f'{"name":32s} {"rom":>8s} {"zstd9":>8s} {"%slot":>6s}  used')
for n, sz, c, _ in rows:
    if c < 0:
        print(f'{n:32s} {sz:>8d} {"OVER 512K":>8s}')
        continue
    print(f'{n:32s} {sz:>8d} {c:>8d} {c/SLOT*100:5.1f}%  {"*" if n in USED else ""}')
print('\ntotal roms:', len(rows), 'already used:', len(USED))