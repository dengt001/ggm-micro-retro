import struct
from elftools.elf.elffile import ELFFile
f=open("prepared/cfw/app","rb"); elf=ELFFile(f)
dynsym=elf.get_section_by_name(".dynsym")
relplt=elf.get_section_by_name(".rel.plt")
plt=elf.get_section_by_name(".plt")
pbase=plt["sh_addr"]
for i,r in enumerate(relplt.iter_relocations()):
    sym=dynsym.get_symbol(r["r_info_sym"])
    if sym.name in ("write","open","ioctl","read"):
        # plt entry: header 20 bytes then 12 bytes each? ARM plt: 20 + 12*i
        print(sym.name, "plt", hex(pbase+20+12*i), "also try", hex(pbase+12*(i+1)))
