"""Dump disassembly of the stock app around an address range."""
import sys

from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB
from elftools.elf.elffile import ELFFile

PATH, START, END = sys.argv[1], int(sys.argv[2], 0), int(sys.argv[3], 0)
MODE = (sys.argv[4] if len(sys.argv) > 4 else "arm").lower()

with open(PATH, "rb") as fh:
    elf = ELFFile(fh)
    t = elf.get_section_by_name(".text")
    base = t["sh_addr"]
    fh.seek(t["sh_offset"] + (START - base))
    blob = fh.read(END - START)

md = Cs(CS_ARCH_ARM, CS_MODE_THUMB if MODE == "thumb" else CS_MODE_ARM)
md.skipdata = True
for i in md.disasm(blob, START):
    print("%#010x  %-8s %s" % (i.address, i.mnemonic, i.op_str))