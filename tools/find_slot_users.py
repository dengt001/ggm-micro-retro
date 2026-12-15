# -*- coding: utf-8 -*-
"""Find code that loads the GOT slots for /dev/fb0, /dev/disp, screen_update."""
import struct
from elftools.elf.elffile import ELFFile
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB

PATH = 'prepared/cfw/app'
FL = open(PATH, 'rb')
E = ELFFile(FL)
S = E.get_section_by_name('.text')
FL.seek(S['sh_offset'])
B = FL.read(S['sh_size'])
BASE = S['sh_addr']

TARGETS = {0x81698: '/dev/fb0', 0x8169c: '/dev/disp', 0x816b4: 'screen_update'}
LO, HI = min(TARGETS) - 0x20, max(TARGETS) + 0x20

md_a = Cs(CS_ARCH_ARM, CS_MODE_ARM)
md_t = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
for md in (md_a, md_t):
    md.skipdata = True
    md.detail = False

found = []
for mode, tag, step in ((CS_MODE_ARM, 'A', 4), (CS_MODE_THUMB, 'T', 2)):
    md = md_a if mode == CS_MODE_ARM else md_t
    for i in range(0, len(B) - 4, 4):
        w, = struct.unpack_from('<I', B, i)
        if not (0 < w < 0x80000):
            continue
        pool_addr = BASE + i
        for off in range(-96, 96, step):
            a = pool_addr + off
            if a < BASE:
                continue
            j = a - BASE
            for ins in md.disasm(B[j:j + 16], a):
                if ins.id == 0:
                    break
                if ins.mnemonic == 'add' and 'pc' in ins.op_str:
                    try:
                        imm = int(ins.op_str.split('#')[-1], 0)
                    except Exception:
                        break
                    tgt = (ins.address + 8 if mode == CS_MODE_ARM else ((ins.address + 4) & ~3)) + imm
                    if LO <= tgt <= HI:
                        found.append((ins.address, tag, tgt, pool_addr, w))
                    break
                if ins.mnemonic.startswith('ldr') or ins.mnemonic.startswith('add'):
                    continue
                break

seen = set()
for a, tag, tgt, pool, w in found:
    key = (a, tgt)
    if key in seen:
        continue
    seen.add(key)
    print('  add@%08x (%s) -> 0x%x %-14s pool@%08x w=%08x' %
          (a, tag, tgt, TARGETS.get(tgt, '?'), pool, w))
print('total', len(seen))