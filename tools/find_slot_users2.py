# -*- coding: utf-8 -*-
"""Find code computing the address of the fb/disp GOT slots (add rX, pc, rY + pool ldr)."""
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
LO, HI = 0x81600, 0x81700


def word(addr):
    off = addr - BASE
    if off < 0 or off + 4 > len(B):
        return None
    return struct.unpack_from('<I', B, off)[0]


results = []
for mode, tag in ((CS_MODE_ARM, 'A'), (CS_MODE_THUMB, 'T')):
    md = Cs(CS_ARCH_ARM, mode)
    md.skipdata = True
    md.detail = True
    insns = [i for i in md.disasm(B, BASE) if not i.mnemonic.startswith('.')]
    idx = {i.address: n for n, i in enumerate(insns)}
    for n, ins in enumerate(insns):
        if ins.mnemonic != 'add' or len(ins.operands) != 3:
            continue
        dst, a, b = ins.operands
        if not (a.type == 1 and b.type == 1):  # ARM_OP_REG == 1
            continue
        if a.reg != 15 or b.reg == 15:
            continue
        # find ldr rB, [pc, #k] within previous 12 instructions
        for m in range(n - 1, max(-1, n - 12), -1):
            p = insns[m]
            if p.mnemonic != 'ldr' or len(p.operands) != 2:
                continue
            if p.operands[0].type != 1 or p.operands[0].reg != b.reg:
                continue
            if p.operands[1].type != 3:  # ARM_OP_MEM
                continue
            if p.operands[1].mem.base != 15:
                continue
            pool = (p.address + 8 if mode == CS_MODE_ARM else ((p.address + 4) & ~3)) + p.operands[1].mem.disp
            w = word(pool)
            if w is None:
                continue
            tgt = (ins.address + 8 if mode == CS_MODE_ARM else ((ins.address + 4) & ~3)) + w
            if LO <= tgt <= HI:
                results.append((ins.address, tag, tgt, pool, w))
            break

for a, tag, tgt, pool, w in sorted(set(results)):
    print('  add@%08x (%s) -> 0x%x %-14s pool@%08x w=%08x' % (a, tag, tgt, TARGETS.get(tgt, '?'), pool, w))
print('total', len(set(results)))