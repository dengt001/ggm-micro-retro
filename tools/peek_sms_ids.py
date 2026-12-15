# -*- coding: utf-8 -*-
"""Peek at candidate SMS roms: header block + readable ASCII strings to confirm identity."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SMS = ROOT / 'SMS（107个）'
CAND = ['Q 强力战机2', 'L 雷霆之刃', 'P 泡泡龙', 'Z 战斧', 'C 超级忍', 'M 米老鼠_梦幻城堡',
        'S 神奇男孩3', 'Z 中华大仙', 'Y 异型战机', 'N 怒之铁拳1', 'R 忍者龙剑传', 'M 米老鼠_魔法大陆']

for n in CAND:
    p = SMS / (n + '.sms')
    b = p.read_bytes()
    off = 0
    # strip a 512-byte copier header when the real header sits 512 bytes later
    if b.find(b'TMR SEGA') != 0x7FF0 and b.find(b'TMR SEGA', 512) == 512 + 0x7FF0:
        off = 512
        b = b[512:]
    hdr = b[0x7FF0:0x7FF0 + 16] if len(b) > 0x8000 else b'TMR SEGA' in b
    strs = [t.decode() for t in re.findall(rb'[ -~]{6,}', b)]
    kept = [t for t in strs if not re.fullmatch(r'[A-Za-z0-9 _\-\.]{1,}', t) is None][:12]
    hits = [t for t in strs if re.search(r'(?i)bubble|rtype|r-type|golden|shinobi|illusion|thunder|'
                                        r'aleste|strike|cloud|wonder|asterix|sonic', t)][:6]
    print(f'--- {n}  size={len(b)} copier_hdr={bool(off)}')
    print('    hdr:', hdr.hex() if isinstance(hdr, bytes) else hdr)
    print('    hits:', hits)
    print('    sample:', [t[:24] for t in strs[:6]])