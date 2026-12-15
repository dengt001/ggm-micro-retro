# -*- coding: utf-8 -*-
"""Fingerprint the GOT-base displacement used to reach the fb0/disp/update slots."""
import collections
from elftools.elf.elffile import ELFFile
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB

PATH = 'prepared/cfw/app'
FL = open(PATH, 'rb')
E = ELFFile(FL)
S = E.get_section_by_name('.text')
FL.seek(S['sh_offset'])
B = FL.read(S['sh_size'])
BASE = S['sh_addr']

SLOTS = {'fb0': 0x81698, 'disp': 0x8169c, 'update': 0x816b4}

disps = collections.Counter()
where = collections.defaultdict(list)
for mode, tag in ((CS_MODE_ARM, 'A'), (CS_MODE_THUMB, 'T')):
    md = Cs(CS_ARCH_ARM, mode)
    md.skipdata = True
    md.detail = True
    for ins in md.disasm(B, BASE):
        if ins.mnemonic.startswith('.') or not ins.mnemonic.startswith('ldr'):
            continue
        for op in ins.operands:
            if op.type == 3 and op.mem.base not in (15, 13, 11) and 0 < op.mem.disp < 0x8000:
                disps[op.mem.disp] += 1
                where[op.mem.disp].append((ins.address, tag))
                break

print('distinct disps:', len(disps))
cands = []
for d, c in disps.items():
    if disps.get(d + 4) and disps.get(d + 0x1c):
        cands.append((d, c, disps[d + 4], disps[d + 0x1c]))
cands.sort(key=lambda t: -(t[1] + t[2] + t[3]))
print('\ncandidate GOT-base displacements (d, d+4, d+0x1c present):')
for d, a, b, c in cands[:12]:
    base = SLOTS['fb0'] - d
    print('  d=0x%04x (%d,%d,%d) -> implied base 0x%x  sites fb0=%s' %
          (d, a, b, c, base, [hex(x) for x, _ in where[d][:4]]))