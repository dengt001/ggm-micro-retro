# -*- ascii -*-
# Plain linear disassembly of a file-vaddr range (ARM mode by default, --thumb for Thumb).
import sys
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB, CS_MODE_LITTLE_ENDIAN
from elftools.elf.elffile import ELFFile

APP = r"prepared\cfw\app"
fh = open(APP, "rb")
data = fh.read()
elf = ELFFile(fh)
t = elf.get_section_by_name('.text')
tstart, toff = t['sh_addr'], t['sh_offset']

lo = int(sys.argv[1], 16)
hi = int(sys.argv[2], 16)
thumb = "--thumb" in sys.argv
md = Cs(CS_ARCH_ARM, (CS_MODE_THUMB if thumb else CS_MODE_ARM) | CS_MODE_LITTLE_ENDIAN)
md.skipdata = True
code = data[toff + (lo - tstart): toff + (hi - tstart)]
for i in md.disasm(code, lo):
    print("  %06x  %-8s %s" % (i.address, i.mnemonic, i.op_str))