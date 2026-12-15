# -*- coding: utf-8 -*-
"""Find ARM instructions carrying display-size immediates (160/144/48/24/240/195)."""
import collections
from elftools.elf.elffile import ELFFile
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM
from capstone.arm import ARM_OP_IMM

PATH = 'prepared/cfw/app'
FL = open(PATH, 'rb')
E = ELFFile(FL)


def sec(name):
    s = E.get_section_by_name(name)
    FL.seek(s['sh_offset'])
    return s, FL.read(s['sh_size'])


T, Tb = sec('.text')
ta = T['sh_addr']

WANT = {160: 'W160', 144: 'H144', 48: 'off48', 24: 'off24', 240: 'W240', 195: 'H195',
        256: 'W256', 192: 'H192', 16: 'x16', 8: 'x8'}

md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
md.detail = True

hits = []
for ins in md.disasm(Tb, ta):
    for op in ins.operands:
        if op.type == ARM_OP_IMM and op.imm in WANT:
            hits.append((ins.address, WANT[op.imm], ins.mnemonic, ins.op_str))
            break

print('total immediate hits:', len(hits))
by = collections.defaultdict(list)
for a, t, m, o in hits:
    by[t].append((a, m, o))
for k in ('W160', 'H144', 'off48', 'off24', 'W240', 'H195'):
    lst = by.get(k, [])
    print('\n=== %s : %d hits ===' % (k, len(lst)))
    for a, m, o in lst[:40]:
        print('  %08x  %-6s %s' % (a, m, o))

print('\n=== clusters: W160 or H144 within 128 bytes of off48/off24 ===')
anchor = sorted(a for a, t, m, o in hits if t in ('off48', 'off24'))
cand = sorted(a for a, t, m, o in hits if t in ('W160', 'H144', 'W240', 'H195'))
for a in cand:
    near = [x for x in anchor if abs(x - a) <= 128]
    if near:
        print('  %08x (%s)  near %s' % (a, dict((x, y) for x, y, _, _ in hits).get(a, ''),
                                        ['%x' % x for x in near]))