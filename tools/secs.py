from elftools.elf.elffile import ELFFile
fh=open("prepared/cfw/app","rb"); elf=ELFFile(fh)
for s in elf.iter_sections():
    print("%-20s addr=%#010x size=%8d off=%#x" % (s.name, s["sh_addr"], s["sh_size"], s["sh_offset"]))
print("entry", hex(elf.header.e_entry))
