# -*- coding: ascii -*-
# Dump disassembly of an address range, using angr CFG blocks to pick ARM/Thumb mode.
import sys, logging
import angr
from angr.analyses.cfg import cfg_fast
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB, CS_MODE_LITTLE_ENDIAN
from capstone.arm import ARM_OP_REG, ARM_OP_MEM, ARM_OP_IMM

logging.getLogger('angr').setLevel('ERROR')
logging.getLogger('cle').setLevel('ERROR')
cfg_fast.CFGFast._remove_redundant_overlapping_blocks = lambda self, **kw: None

PATH = r'prepared/cfw/app'
lo = int(sys.argv[1], 16)
hi = int(sys.argv[2], 16)

proj = angr.Project(PATH, auto_load_libs=False)
mo = proj.loader.main_object
BASE = mo.mapped_base
cfg = proj.analyses.CFGFast(normalize=True, data_references=True, resolve_indirect_jumps=True)
TXT = mo.sections_map['.text']
FL = open(PATH, 'rb')
md_a = Cs(CS_ARCH_ARM, CS_MODE_ARM | CS_MODE_LITTLE_ENDIAN)
md_t = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_LITTLE_ENDIAN)

blocks = []
for b in cfg.kb.functions.values():
    pass
addrs = []
for node in cfg.model.nodes():
    a = node.addr - BASE
    if lo <= a < hi and node.block is not None:
        addrs.append((a, node.block.size, bool(node.block.thumb)))
addrs.sort()
if not addrs:
    addrs = [(lo, hi - lo, False)]

print('# base=0x%x' % BASE)
for a, size, th in addrs:
    md = md_t if th else md_a
    off = TXT.offset + (a - TXT.vaddr)
    FL.seek(off)
    code = FL.read(size)
    print('-- block 0x%06x (%s)' % (a, 'T' if th else 'A'))
    for i in md.disasm(code, a):
        print('  %06x  %-8s %s' % (i.address, i.mnemonic, i.op_str))