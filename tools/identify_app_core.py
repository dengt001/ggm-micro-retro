# -*- coding: utf-8 -*-
"""Identify the emulator core inside the device app by scanning printable strings."""
import re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CANDS = [ROOT / 'prepared/cfw/app', ROOT / 'prepared/app', ROOT / 'prepared/cfw/systemfs.fs']
KEYS = ['sms', 'SMS', 'Sega', 'SEGA', 'Master System', 'Game Gear', 'z80', 'Z80', 'nes', 'NES',
        '6502', 'mapper', 'Mapper', 'smsplus', 'SmsPlus', 'genplus', 'Genesis', 'mednafen',
        'fceux', 'InfoNES', 'nestopia', 'vdp', 'VDP', 'gg', 'emu', 'Emu', 'rom', 'ROM', 'zstd']

for p in CANDS:
    if not p.exists():
        print(f'{p.name}: missing')
        continue
    b = p.read_bytes()
    print(f'=== {p} ({len(b)} B) ===')
    if b[:4] != b'\x7fELF':
        print('  not ELF')
        continue
    s = re.findall(rb'[ -~]{5,}', b)
    hits = {}
    for tok in s:
        t = tok.decode()
        for k in KEYS:
            if k in t:
                hits.setdefault(k, set()).add(t[:120])
    for k in KEYS:
        if k in hits:
            v = sorted(hits[k])[:8]
            print(f'  [{k}] ' + ' | '.join(v))