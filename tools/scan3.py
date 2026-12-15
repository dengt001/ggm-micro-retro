import capstone
from elftools.elf.elffile import ELFFile
fh=open("prepared/cfw/app","rb"); elf=ELFFile(fh)
t=elf.get_section_by_name(".text"); base=t["sh_addr"]; size=t["sh_size"]
fh.seek(t["sh_offset"]); blob=fh.read(size)
print("text", hex(base), size)
for m in (capstone.CS_MODE_ARM, capstone.CS_MODE_THUMB):
    md=capstone.Cs(capstone.CS_ARCH_ARM, m); md.skipdata=True
    ins=list(md.disasm(blob, base))
    ic=sum(1 for x in ins if x.mnemonic in ("bl","blx","blxeq","blne"))
    print("mode", m, "ins", len(ins), "calls", ic)
md=capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM); md.skipdata=True
ins=list(md.disasm(blob, base))
def tgt(op):
    o=op.strip().lstrip("#")
    try: return int(o,16)
    except: return None
io=[i for i,x in enumerate(ins) if x.mnemonic.startswith("bl") and tgt(x.op_str)==0x66e4]
print("ioctl@0x66e4 calls", len(io))
for i in io:
    for j in range(i-1, max(i-10,0), -1):
        y=ins[j]
        if y.mnemonic=="mov" and y.op_str.replace(" ","").startswith("r1,#"):
            print(hex(y.address), "cmd", y.op_str.split("#")[1], "ioctl@", hex(ins[i].address)); break
