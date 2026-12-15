# -*- coding: utf-8 -*-
"""Structure report for the GGM app ELF."""
import sys
from elftools.elf.elffile import ELFFile

path = sys.argv[1] if len(sys.argv) > 1 else 'prepared/cfw/app'
f = open(path, 'rb')
e = ELFFile(f)
h = e.header
print('class', e.elfclass, 'machine', h.e_machine, 'type', h.e_type, 'entry', hex(h.e_entry))
for s in e.iter_sections():
    print('%-16s addr %08x off %06x size %6d flags %d' % (
        s.name, s['sh_addr'], s['sh_offset'], s['sh_size'], s['sh_flags']))
print()
for sec in e.iter_sections():
    if sec.name in ('.dynsym', '.symtab'):
        syms = [x.name for x in sec.iter_symbols() if x.name]
        print(sec.name, len(syms))
        for n in syms[:60]:
            print('   ', n)