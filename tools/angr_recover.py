# -*- coding: utf-8 -*-
"""Recover function-level structure of the GGM app and locate the video/fb code."""
import logging
import angr
from angr.analyses.cfg import cfg_fast
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB
from capstone.arm import ARM_OP_IMM, ARM_OP_REG, ARM_OP_MEM

logging.getLogger('angr').setLevel('ERROR')
logging.getLogger('cle').setLevel('ERROR')
cfg_fast.CFGFast._remove_redundant_overlapping_blocks = lambda self, **kw: None

PATH = r'prepared/cfw/app'
proj = angr.Project(PATH, auto_load_libs=False)
mo = proj.loader.main_object
cfg = proj.analyses.CFGFast(normalize=True, data_references=True, resolve_indirect_jumps=True)
print('functions:', len(cfg.kb.functions), flush=True)

RO = mo.sections_map['.rodata']
ro_lo, ro_hi = RO.vaddr, RO.vaddr + RO.memsize
TXT = mo.sections_map['.text']

STRINGS = {'/dev/fb0': 0x6b768, '/dev/disp': 0x6b75c,
           'screen_update': 0x6b620, 'TMR SEGA': 0x6b090,
           'machine_sms': 0x6b20c, 'machine_gg2in1': 0x6b258}
WANT = {160: 'W160', 144: 'H144', 240: 'W240', 195: 'H195', 192: 'H192'}

FL = open(PATH, 'rb')
md_a = Cs(CS_ARCH_ARM, CS_MODE_ARM)
md_t = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
for md in (md_a, md_t):
    md.detail = True
    md.skipdata = True


def code(addr, size):
    off = addr - TXT.vaddr
    if off < 0 or off + size > TXT.memsize:
        return b''
    FL.seek(TXT.offset + off)
    return FL.read(size)


def word(addr):
    return int.from_bytes(code(addr, 4), 'little')


func_hits, str_refs = {}, {}


def scan_block(addr, size, thumb):
    md = md_t if thumb else md_a
    out = []
    for ins in md.disasm(code(addr, size), addr):
        if ins.mnemonic.startswith('.'):
            continue
        out.append(ins)
    return out


for fn in cfg.kb.functions.values():
    if fn.is_plt or fn.is_simprocedure:
        continue
    imms, refs = set(), []
    for blk in fn.blocks:
        th = bool(getattr(blk, 'thumb', False))
        for ins in scan_block(blk.addr, blk.size, th):
            for op in ins.operands:
                if op.type == ARM_OP_IMM:
                    if op.imm in WANT and op.imm > 100:
                        imms.add(WANT[op.imm])
                    if ro_lo <= op.imm < ro_hi:
                        refs.append((op.imm, ins.address))
                elif op.type == ARM_OP_MEM and op.mem.base == 15:
                    w = word(ins.address + 4 + op.mem.disp) if not th else \
                        word(((ins.address + 4) & ~3) + op.mem.disp)
                    if ro_lo <= w < ro_hi:
                        refs.append((w, ins.address))
            if ins.mnemonic == 'add' and len(ins.operands) == 3 and \
               ins.operands[1].type == ARM_OP_REG and ins.operands[1].reg == 15 and \
               ins.operands[2].type == ARM_OP_IMM:
                tgt = (ins.address + 8 if not th else ((ins.address + 4) & ~3)) + ins.operands[2].imm
                if ro_lo <= tgt < ro_hi:
                    refs.append((tgt, ins.address))
    if imms:
        func_hits[fn.addr] = (sorted(imms), fn.name)
    for tgt, at in refs:
        for name, sa in STRINGS.items():
            if abs(tgt - sa) < 64:
                str_refs.setdefault(name, set()).add((fn.addr, fn.name, hex(at)))

print('\n=== functions referencing key strings ===')
for name in STRINGS:
    print('%-14s %s' % (name, sorted(str_refs.get(name, []))[:8]))

print('\n=== functions with 160 + 144 ===')
for a, (im, nm) in sorted(func_hits.items()):
    if 'W160' in im and 'H144' in im:
        print('  %08x %-26s %s' % (a, nm, im))

print('\n=== functions with 240 + (192|195) ===')
for a, (im, nm) in sorted(func_hits.items()):
    if 'W240' in im and ({'H192', 'H195'} & set(im)):
        print('  %08x %-26s %s' % (a, nm, im))

print('\n=== functions with 192 + 256-less, small imm sets ===')
for a, (im, nm) in sorted(func_hits.items()):
    if 'H192' in im and 'W240' not in im:
        print('  %08x %-26s %s' % (a, nm, im))