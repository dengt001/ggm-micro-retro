import capstone, struct
from elftools.elf.elffile import ELFFile
f=open("prepared/cfw/app","rb"); e=ELFFile(f)
sec=[s for s in e.iter_sections() if s.name==".text"][0]
base=sec["sh_addr"]; data=sec.data()
md=capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM); md.detail=False
ins=list(md.disasm(data, base))
# find bl targets to 0x66e4 (ioctl wrapper)
for i,x in enumerate(ins):
    if x.mnemonic=="bl" and x.op_str.strip()=="#0x66e4":
        # look back up to 8 instrs for mov r1, #imm
        for j in range(i-1, max(i-9,0), -1):
            y=ins[j]
            if y.mnemonic=="mov" and y.op_str.startswith("r1, #"):
                try: v=int(y.op_str.split("#")[1],0)
                except: v=None
                print(hex(y.address), "cmd", hex(v) if v is not None else y.op_str, "-> ioctl at", hex(x.address))
                break
