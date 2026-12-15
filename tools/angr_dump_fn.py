# -*- coding: utf-8 -*-
"""Dump disassembly of candidate video functions (correct ARM/Thumb per block)."""
import logging
import sys
import angr
from angr.analyses.cfg import cfg_fast
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB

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


def dump(fn_addr, limit=120):
    fn = cfg.kb.functions.get(fn_addr)
    if fn is None:
        print('no function at %x' % fn_addr)
        return
    print('\n########## %08x  blocks=%d' % (fn_addr, len(list(fn.blocks))))
    n = 0
    for blk in sorted(fn.blocks, key=lambda b: b.addr):
        th = bool(getattr(blk, 'thumb', False))
        md = md_t if th else md_a
        off = blk.addr - TXT.vaddr
        FL.seek(TXT.offset + off)
        code = FL.read(blk.size)
        print('  -- block %x (%s)' % (blk.addr, 'T' if th else 'A'))
        for ins in md.disasm(code, blk.addr):
            print('   %08x  %-7s %s' % (ins.address, ins.mnemonic, ins.op_str))
            n += 1
            if n > limit:
                return


for a in sys.argv[1:]:
    dump(BASE + int(a, 16))