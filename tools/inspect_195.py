# -*- coding: utf-8 -*-
"""Print context around the 25 'imm 195' sites, plus check for 144/160/240 nearby."""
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
sites = []
for mode, mn in ((CS_MODE_ARM, 'A'), (CS_MODE_THUMB, 'T')):
    md = Cs(CS_ARCH_ARM, mode)
    md.skipdata = True
    md.detail = True
    for ins in md.disasm(B, BASE):
        if ins.mnemonic.startswith('.'):
            continue
        for op in ins.operands:
            if op.type == ARM_OP_IMM and op.imm == 195:
                sites.append((ins.address, mn))
                break

print('195-sites:', len(sites))
allhits = []
for mode, mn in ((CS_MODE_ARM, 'A'), (CS_MODE_THUMB, 'T')):
    md = Cs(CS_ARCH_ARM, mode)
    md.skipdata = True
    md.detail = True
    for ins in md.disasm(B, BASE):
        if ins.mnemonic.startswith('.'):
            continue
        for op in ins.operands:
            if op.type == ARM_OP_IMM and op.imm in WANT and op.imm != 195:
                allhits.append((ins.address, WANT[op.imm], mn))
                break

for addr, mn in sites:
    near = sorted(set('%s@%x' % (t, a) for a, t, m in allhits if m == mn and abs(a - addr) <= 400))
    print('\n=== 195 site %08x (%s) nearby: %s' % (addr, mn, ' '.join(near[:12])))
    mode = CS_MODE_ARM if mn == 'A' else CS_MODE_THUMB
    md = Cs(CS_ARCH_ARM, mode)
    md.skipdata = True
    start = addr - 60
    off = start - BASE
    for ins in md.disasm(B[off:off + 160], start):
        mark = ' <<<' if ins.address == addr else ''
        print('   %08x %-8s %s%s' % (ins.address, ins.mnemonic, ins.op_str, mark))