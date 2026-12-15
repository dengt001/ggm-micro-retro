# -*- coding: utf-8 -*-
"""Find callers of a function and functions containing 240x180 / 160x144 size constants."""
import logging
import sys
import angr
from angr.analyses.cfg import cfg_fast
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB
from capstone.arm import ARM_OP_IMM

logging.getLogger('angr').setLevel('ERROR')
logging.getLogger('cle').setLevel('ERROR')
cfg_fast.CFGFast._remove_redundant_overlapping_blocks = lambda self, **kw: None

PATH = r'prepared/cfw/app'
proj = angr.Project(PATH, auto_load_libs=False)
mo = proj.loader.main_object
BASE = mo.mapped_base
cfg = proj.analyses.CFGFast(normalize=True, data_references=True, resolve_indirect_jumps=True)
TXT = mo.sections_map['.text']
FL = open(PATH, 'rb')
md_a = Cs(CS_ARCH_ARM, CS_MODE_ARM)
md_t = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
for md in (md_a, md_t):
    md.detail = True
    md.skipdata = True

WANT = {160: 'W160', 144: 'H144', 240: 'W240', 180: 'H180', 192: 'H192', 195: 'H195'}


def blocks_of(fn):
    for blk in fn.blocks:
        th = bool(getattr(blk, 'thumb', False))
        md = md_t if th else md_a
        FL.seek(TXT.offset + (blk.addr - TXT.vaddr))
        yield blk, list(md.disasm(FL.read(blk.size), blk.addr))


if len(sys.argv) > 1 and sys.argv[1] == 'callers':
    for tgt in sys.argv[2:]:
        t = BASE + int(tgt, 16)
        print('\n=== callers of %s ===' % tgt)
        for fn in cfg.kb.functions.values():
            if fn.is_plt or fn.is_simprocedure:
                continue
            for blk, insns in blocks_of(fn):
                for ins in insns:
                    if ins.mnemonic.startswith('.'):
                        continue
                    if ins.mnemonic in ('bl', 'blx', 'b', 'b.w') and ins.operands and \
                       ins.operands[0].type == ARM_OP_IMM and ins.operands[0].imm == t:
                        print('  %08x in %s' % (ins.address - BASE, fn.name))
    raise SystemExit

print('=== functions with (240,180) ===')
for fn in cfg.kb.functions.values():
    if fn.is_plt or fn.is_simprocedure:
        continue
    im = set()
    for blk, insns in blocks_of(fn):
        for ins in insns:
            if ins.mnemonic.startswith('.'):
                continue
            for op in ins.operands:
                if op.type == ARM_OP_IMM and op.imm in WANT and op.imm > 100:
                    im.add(WANT[op.imm])
    if {'W240', 'H180'} <= im:
        print('  %08x %-26s %s' % (fn.addr - BASE, fn.name, sorted(im)))

print('\n=== functions with (160,144,180) ===')
for fn in cfg.kb.functions.values():
    if fn.is_plt or fn.is_simprocedure:
        continue
    im = set()
    for blk, insns in blocks_of(fn):
        for ins in insns:
            if ins.mnemonic.startswith('.'):
                continue
            for op in ins.operands:
                if op.type == ARM_OP_IMM and op.imm in WANT and op.imm > 100:
                    im.add(WANT[op.imm])
    if {'W160', 'H144', 'H180'} <= im:
        print('  %08x %-26s %s' % (fn.addr - BASE, fn.name, sorted(im)))