# -*- coding: utf-8 -*-
"""Scan app .text (ARM + Thumb, skipdata) for display-size immediates and clusters."""
import collections
from elftools.elf.elffile import ELFFile
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB
from capstone.arm import ARM_OP_IMM

PATH = 'prepared/cfw/app'
FL = open(PATH, 'rb')
E = ELFFile(FL)
S = E.get_section_by_name('.text')
FL.seek(S['sh_offset'])
B = FL.read(S['sh_size'])
BASE = S['sh_addr']

WANT = {160: 'W160', 144: 'H144', 48: 'o48', 24: 'o24', 240: 'W240', 195: 'H195'}
hits = []
for mode, mname in ((CS_MODE_ARM, 'A'), (CS_MODE_THUMB, 'T')):
    md = Cs(CS_ARCH_ARM, mode)
    md.skipdata = True
    md.detail = True
    for ins in md.disasm(B, BASE):
        if ins.mnemonic.startswith('.'):
            continue
        for op in ins.operands:
            if op.type == ARM_OP_IMM and op.imm in WANT:
                hits.append((ins.address, WANT[op.imm], mname, ins.mnemonic, ins.op_str))
                break

print('hits:', len(hits))
cnt = collections.Counter(h[1] for h in hits)
print(dict(cnt))

for tag in ('W160', 'H144', 'W240', 'H195'):
    print('\n=== %s ===' % tag)
    for a, t, m, mn, o in hits:
        if t == tag:
            print('  %08x %s  %-7s %s' % (a, m, mn, o))

print('\n=== clusters (diff tags, same mode, <=96B) ===')
for i, h in enumerate(hits):
    for g in hits[i + 1:]:
        if g[2] != h[2]:
            continue
        d = g[0] - h[0]
        if 0 < d <= 96 and g[1] != h[1]:
            print('  %08x %s(%s) .. %08x %s(%s)  d=%d' % (h[0], h[1], h[2], g[0], g[1], g[2], d))