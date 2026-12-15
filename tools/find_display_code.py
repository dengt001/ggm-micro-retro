# -*- coding: utf-8 -*-
"""Locate display/scaling code in the GGM app by literal-constant scanning."""
import struct, sys
from elftools.elf.elffile import ELFFile
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB

PATH = 'prepared/cfw/app'
FL = open(PATH, 'rb')
E = ELFFile(FL)
TEXT = E.get_section_by_name('.text')
DATA = E.get_section_by_name('.data')
RO = E.get_section_by_name('.rodata')
text_addr, text_data = TEXT['sh_addr'], TEXT['sh_data'] if hasattr(TEXT, 'sh_data') else None
tb = FL.read() if False else None


def sec_bytes(sec):
    FL.seek(sec['sh_offset'])
    return FL.read(sec['sh_size'])


T = sec_bytes(TEXT)
R = sec_bytes(RO)
D = sec_bytes(DATA)
DQ = E.get_section_by_name('.data.rel.ro')
Q = sec_bytes(DQ) if DQ else b''

FLOATS = {160.0: 'f160', 144.0: 'f144', 240.0: 'f240', 195.0: 'f195',
          256.0: 'f256', 192.0: 'f192', 1.5: 'f1.5'}
INTS = {160: 'i160', 144: 'i144', 240: 'i240', 195: 'i195', 256: 'i256', 192: 'i192'}

md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
md.detail = False


def scan(blob, base, label):
    hits = []
    for i in range(0, len(blob) - 4, 4):
        v, = struct.unpack_from('<I', blob, i)
        f, = struct.unpack_from('<f', blob, i)
        tag = None
        if v in INTS:
            tag = INTS[v]
        if f in FLOATS:
            tag = FLOATS[f]
        if tag:
            hits.append((base + i, tag, v))
    print('=== %s hits: %d' % (label, len(hits)))
    return hits


for name, blob, base in (('.text', T, text_addr), ('.rodata', R, RO['sh_addr']),
                         ('.data', D, DATA['sh_addr']), ('.data.rel.ro', Q, DQ['sh_addr'] if DQ else 0)):
    hits = scan(blob, base, name)
    if name != '.text':
        recs = hits
    else:
        recs = hits

# group hits by proximity, show code around clusters of interest
allh = []
for name, blob, base in (('.text', T, text_addr), ('.rodata', R, RO['sh_addr'])):
    for a, tag, v in scan(blob, base, name):
        allh.append((a, tag, name))
allh.sort()
print('\n--- clusters (>=2 different tags within 64 bytes) ---')
clusters = []
for a, tag, name in allh:
    if clusters and a - clusters[-1][-1][0] <= 64:
        clusters[-1].append((a, tag, name))
    else:
        clusters.append([(a, tag, name)])
for c in clusters:
    if len(c) >= 2 and len(set(t for _, t, _ in c)) >= 2:
        print(' '.join('%s@%x' % (t, a) for a, t, _ in c))


def disasm(addr, n=28):
    off = addr - text_addr
    if off < 0 or off >= len(T):
        return
    print('\n### disasm @%x' % addr)
    for ins in md.disasm(T[off:off + n * 4], addr):
        print('  %08x  %-8s %s' % (ins.address, ins.mnemonic, ins.op_str))


for c in clusters:
    tags = set(t for _, t, _ in c)
    if {'f160', 'f144'} & tags and {'i240', 'f240', 'i195'} & tags:
        print('\n>>> candidate cluster:', ' '.join('%s@%x' % (t, a) for a, t, _ in c))
        disasm(max(text_addr, c[0][0] - 160), 60)