# -*- coding: utf-8 -*-
"""Estimate payload (4096-aligned, as written) for candidate groups 6/7."""
from pathlib import Path
import zstandard as zstd

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'GG（103个）'
SLOT = 524288
BS = 4096
FREE_NANDH_KB = 3385          # measured after writing groups 4/5
IMG_TEMP_KB = 235277 // 1024 + 1

CAND = {
    6: ['B 波斯王子', 'J 机械战警3', 'N 怒之铁拳1', 'H 海豚历险记1', 'M 米老鼠_王国传说', 'T 铁头小子'],
    7: ['X 星球大战1', 'Z 蜘蛛侠2', 'Y 异形3', 'X 辛普森一家', 'S 索尼克赛车1', 'S 上尉密令'],
}
for g, lst in CAND.items():
    total_raw = total_c = total_alloc = 0
    print(f'--- group {g} ---')
    for name in lst:
        data = (SRC / (name + '.gg')).read_bytes()
        c = len(zstd.ZstdCompressor(level=9).compress(data))
        pad = c + (-c) % BS
        total_raw += len(data)
        total_c += c
        total_alloc += pad
        print(f'  {name[2:]:14s} rom {len(data):>7d}  comp {c:>7d}  alloc {pad:>7d} ({c/SLOT*100:4.1f}%)')
    print(f'  TOTAL comp {total_c} B = {total_c/1024:.0f} KiB ; allocated {total_alloc} B = {total_alloc/1024:.0f} KiB')
    if g == 6:
        budget = FREE_NANDH_KB - IMG_TEMP_KB
        print(f'  nandh budget {budget} KiB -> {"FITS, spare " + str(budget - total_alloc//1024) + " KiB" if total_alloc//1024 <= budget else "DOES NOT FIT"}')