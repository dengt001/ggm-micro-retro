# -*- coding: utf-8 -*-
"""Where does 'TMR SEGA' live in these roms?"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'GG（103个）'
CHECK = ['L 洛克人', 'S 索尼克2', 'S 索尼克赛车1', 'W 网球', 'G 灌篮高手',
         'S 索尼克弹珠台', 'S 索尼克迷宫', 'T 太空哈利']
for n in CHECK:
    p = SRC / (n + '.gg')
    b = p.read_bytes()
    idx = b.find(b'TMR SEGA')
    tail = b.find(b'TMR SEGA', 0x7000)
    print(f'{n:14s} size={len(b):>7} TMR@{idx if idx>=0 else "-1"} '
          f'(tail {tail if tail>=0 else "-1"}) head={b[:16].hex()}')