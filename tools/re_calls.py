"""List every call to a given target address with the register setup before it."""
import sys

from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM
from elftools.elf.elffile import ELFFile

PATH = sys.argv[1]
TARGET = int(sys.argv[2], 0)
BACK = int(sys.argv[3]) if len(sys.argv) > 3 else 12

with open(PATH, "rb") as fh:
    elf = ELFFile(fh)
    t = elf.get_section_by_name(".text")
    base = t["sh_addr"]
    fh.seek(t["sh_offset"])
    blob = fh.read(t["sh_size"])

md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
md.skipdata = True
ins = list(md.disasm(blob, base))
print("total insns", len(ins))

hits = []
for i, x in enumerate(ins):
    if x.mnemonic.startswith("bl") and x.op_str.replace(" ", "").replace("#", "") == hex(TARGET):
        hits.append(i)
print("call sites:", len(hits))
for i in hits:
    print("\n---- call @ %#x" % ins[i].address)
    for j in range(max(0, i - BACK), i + 1):
        y = ins[j]
        print("   %#010x  %-8s %s" % (y.address, y.mnemonic, y.op_str))
