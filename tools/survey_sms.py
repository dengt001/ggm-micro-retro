# -*- coding: utf-8 -*-
"""Analyse the SMS folder: size, mapper hint, header, and 160x144 friendliness hints."""
from pathlib import Path
import hashlib

ROOT = Path(__file__).resolve().parent.parent
SMS = ROOT / 'SMS（107个）'
SLOT = 524288

rows = []
for f in sorted(SMS.glob('*.sms')):
    b = f.read_bytes()
    n = len(b)
    hdr = b.find(b'TMR SEGA', 0x7FF0 if n <= 0x8000 else max(0x7FF0, n - 0x10))
    # header for SMS lives at 0x7FF0 for 32k, or at size-0x10 (last 16 bytes before checksum region)
    hdr2 = b.find(b'TMR SEGA')
    mapper = 'sega'
    if hdr2 < 0:
        mapper = 'NO-HDR'
    rows.append((f.stem, n, hdr2, mapper))

big = [r for r in rows if r[1] > SLOT]
print(f'total {len(rows)} roms; over 512KiB: {len(big)}')
for r in big:
    print(f'  {r[0]:28s} {r[1]:>8}')
print('\nno TMR SEGA header:')
for r in rows:
    if r[2] < 0:
        print(f'  {r[0]:28s} {r[1]:>8}')
print('\n--- all roms (size, header offset) ---')
for name, n, h, m in rows:
    print(f'{name:30s} {n:>8} hdr@{h if h >= 0 else "-"}')