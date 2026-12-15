# -*- coding: utf-8 -*-
"""Dig into the app binary: which machine/CPU cores are linked in?"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
p = ROOT / 'prepared/cfw/app'
b = p.read_bytes()
s = [t.decode() for t in re.findall(rb'[ -~]{4,}', b)]

def show(pred, limit=40):
    seen = []
    for t in s:
        if pred(t) and t not in seen:
            seen.append(t)
    for t in seen[:limit]:
        print('   ', t)
    print(f'    ... total {len(seen)}')

print('=== machine/ entries ===')
show(lambda t: t.startswith('machine/'))
print('\\n=== cpu/ entries ===')
show(lambda t: t.startswith('cpu/') or t.startswith('cpu_'))
print('\\n=== snd/ entries ===')
show(lambda t: t.startswith('snd/') or t.startswith('sound/'))
print('\\n=== vdp/ entries ===')
show(lambda t: t.startswith('vdp'))
print('\\n=== anything with nes (case-insens) ===')
show(lambda t: 'nes' in t.lower() and len(t) < 60, 60)
print('\\n=== mapper / ppu / apu ===')
show(lambda t: any(k in t.lower() for k in ('mapper', 'ppu', 'apu', '6502', 'ines')), 60)